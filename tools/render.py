"""Headless PNG preview of an STL with VTK (offscreen, works on macOS).

Two views side by side: isometric from above, and a half-section seen from
the side, so internal features (slots, floors, rims) are visible.
"""

from __future__ import annotations

import math
from pathlib import Path

import vtk

COLOR = (0.30, 0.55, 0.75)
CUT_COLOR = (0.85, 0.45, 0.25)
SIZE = (1600, 900)


def _reader(stl: Path):
    r = vtk.vtkSTLReader()
    r.SetFileName(str(stl))
    r.Update()
    return r


def _actor(port, color):
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(port)
    normals.SetFeatureAngle(35)
    normals.SplittingOn()
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(normals.GetOutputPort())
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    prop = actor.GetProperty()
    prop.SetColor(*color)
    prop.SetSpecular(0.2)
    prop.SetSpecularPower(20)
    return actor


def _renderer(viewport, actors, azimuth, elevation, label):
    ren = vtk.vtkRenderer()
    ren.SetViewport(*viewport)
    ren.SetBackground(1, 1, 1)
    for a in actors:
        ren.AddActor(a)
    cam = ren.GetActiveCamera()
    cam.SetViewUp(0, 0, 1)
    cam.SetPosition(1, 0, 0)
    cam.SetFocalPoint(0, 0, 0)
    cam.Azimuth(azimuth)
    cam.Elevation(elevation)
    cam.OrthogonalizeViewUp()
    ren.ResetCamera()
    cam.ParallelProjectionOn()
    ren.ResetCamera()
    cam.Zoom(0.9)
    text = vtk.vtkTextActor()
    text.SetInput(label)
    text.GetTextProperty().SetColor(0.2, 0.2, 0.2)
    text.GetTextProperty().SetFontSize(22)
    text.SetPosition(15, 15)
    ren.AddViewProp(text)
    return ren


def render(stl: Path, png: Path, title: str) -> None:
    reader = _reader(stl)
    bounds = reader.GetOutput().GetBounds()
    cx = (bounds[0] + bounds[1]) / 2
    cy = (bounds[2] + bounds[3]) / 2

    full = _actor(reader.GetOutputPort(), COLOR)

    # Keep the half with y >= centre and look at the cut face from -y.
    plane = vtk.vtkPlane()
    plane.SetOrigin(cx, cy, 0)
    plane.SetNormal(0, 1, 0)
    clip = vtk.vtkClipPolyData()
    clip.SetInputConnection(reader.GetOutputPort())
    clip.SetClipFunction(plane)
    half = _actor(clip.GetOutputPort(), COLOR)
    cutter = vtk.vtkCutter()
    cutter.SetInputConnection(reader.GetOutputPort())
    cutter.SetCutFunction(plane)
    strips = vtk.vtkStripper()
    strips.SetInputConnection(cutter.GetOutputPort())
    loops = vtk.vtkPolyData()
    strips.Update()
    loops.SetPoints(strips.GetOutput().GetPoints())
    loops.SetPolys(strips.GetOutput().GetLines())
    tri = vtk.vtkTriangleFilter()
    tri.SetInputData(loops)
    cut_mapper = vtk.vtkPolyDataMapper()
    cut_mapper.SetInputConnection(tri.GetOutputPort())
    cut = vtk.vtkActor()
    cut.SetMapper(cut_mapper)
    cut.GetProperty().SetColor(*CUT_COLOR)
    cut.GetProperty().LightingOff()

    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetSize(*SIZE)
    win.AddRenderer(_renderer((0, 0, 0.5, 1), [full], -35, 25, f"{title} — isometric"))
    win.AddRenderer(_renderer((0.5, 0, 1, 1), [half, cut], -90, 10, f"{title} — half section"))
    win.Render()

    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.Update()
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(png))
    writer.SetInputConnection(grab.GetOutputPort())
    writer.Write()


def render_detail(stl: Path, png: Path, title: str, z_focus: float, r_focus: float,
                  sector: float = 50.0) -> None:
    """Close-ups of a wall sector around +X at height z_focus.

    Left: seen from outside, slightly from above. Right: from above-outside,
    a narrower sector, so openings between layers are visible.
    """
    keep = []
    reader = _reader(stl)
    keep.append(reader)

    def wedge(half, z_half):
        port = reader.GetOutputPort()
        planes = []
        for ang, sgn in ((-half, 1), (half, -1)):
            t = math.radians(ang)
            planes.append(((0, 0, 0), (-math.sin(t) * sgn, math.cos(t) * sgn, 0)))
        planes.append(((0, 0, z_focus - z_half), (0, 0, 1)))
        planes.append(((0, 0, z_focus + z_half), (0, 0, -1)))
        for origin, normal in planes:
            pl = vtk.vtkPlane()
            pl.SetOrigin(*origin)
            pl.SetNormal(*normal)
            c = vtk.vtkClipPolyData()
            c.SetInputConnection(port)
            c.SetClipFunction(pl)
            c.Update()
            keep.extend([pl, c])
            port = c.GetOutputPort()
        return port

    def view(vp, port, pos, focal, scale, label):
        ren = _renderer(vp, [_actor(port, COLOR)], 0, 0, label)
        cam = ren.GetActiveCamera()
        cam.SetPosition(*pos)
        cam.SetFocalPoint(*focal)
        cam.SetViewUp(0, 0, 1)
        cam.ParallelProjectionOn()
        ren.ResetCamera()
        cam.SetParallelScale(scale)
        return ren

    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetSize(*SIZE)
    win.AddRenderer(view((0, 0, 0.5, 1), wedge(sector / 2, 8), (r_focus + 100, 0, z_focus + 25),
                         (r_focus, 0, z_focus), 14, f"{title} — outside, {sector:.0f}° sector"))
    win.AddRenderer(view((0.5, 0, 1, 1), wedge(sector / 4, 3), (r_focus + 60, -25, z_focus + 90),
                         (r_focus, 0, z_focus), 9, f"{title} — from above, {sector / 2:.0f}° sector"))
    win.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.Update()
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(png))
    writer.SetInputConnection(grab.GetOutputPort())
    writer.Write()
    del keep
