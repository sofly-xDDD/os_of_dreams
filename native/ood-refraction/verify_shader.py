"""Headless test of the actual pinned Glass fragment shader, not a mock UI.

Run with Python + ModernGL, NumPy, Mesa EGL. A synthetic texture lets the
test isolate optical displacement from blur and rim tint. The desktop
integration, actual GPU performance and packaged KWin ABI are separate tests.
"""
import argparse
import hashlib
from pathlib import Path
import tarfile
import numpy as np
import moderngl

SOURCE_SHA = "ba578a0896839f4eebf58be2c673d93e18d845897f77ed88a42f17c6111458c9"
SDF_SHA = "691f0da818d95f3e3f64f87d230da08c00935f7c5efedec56667183521c43935"
COMMIT = "a589608d036b3742b3cbae1632428419ededadb3"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def compile_sources(archive, sdf):
    if sha(archive.read_bytes()) != SOURCE_SHA:
        raise ValueError("Upstream archive digest mismatch")
    if sha(sdf.read_bytes()) != SDF_SHA:
        raise ValueError("KWin SDF digest mismatch")
    with tarfile.open(archive, "r:gz") as tar:
        def read(name):
            member = f"kwin-effects-glass-{COMMIT}/src/shaders/{name}"
            return tar.extractfile(member).read().decode()
        compat = read("compat_core.glsl")
        glass = read("glass.glsl").replace('#include "snells-glass.glsl"', read("snells-glass.glsl")).replace('#include "rim.glsl"', read("rim.glsl"))
        fragment = compat + "\n" + read("onscreen_rounded.glsl").replace('#include "sdf.glsl"', sdf.read_text()).replace('#include "oklab.glsl"', read("oklab.glsl")).replace('#include "glass.glsl"', glass)
        vertex = compat + "\n" + read("onscreen_rounded_vertex.glsl")
    return vertex, fragment

def render(archive, sdf, image=None):
    ctx = moderngl.create_standalone_context(backend="egl", require=310)
    vertex, fragment = compile_sources(archive, sdf)
    program = ctx.program(vertex_shader=vertex, fragment_shader=fragment)
    width, height = 480, 128
    # Distinct, non-symmetric colors and sharp lines are useful optical probes.
    y,x = np.mgrid[0:height,0:width]
    bg = np.stack((np.where((x//12)%2, 235, 35),
                   np.where((y//10)%2, 210, 45),
                   np.where(((x+y)//16)%2, 225, 65),
                   np.full_like(x, 255)), axis=-1).astype("u1")
    texture = ctx.texture((width,height), 4, bg.tobytes())
    texture.filter = (moderngl.LINEAR, moderngl.LINEAR)
    texture.repeat_x = texture.repeat_y = False
    texture.use(0)
    fb = ctx.simple_framebuffer((width,height), components=4)
    fb.use()
    ctx.viewport = (0,0,width,height)
    points = np.array([[0,0,0,0],[width,0,1,0],[0,height,0,1],[width,height,1,1]],dtype="f4")
    vbo = ctx.buffer(points.tobytes())
    vao = ctx.vertex_array(program, [(vbo,"2f 2f","position","texcoord")])
    matrix = np.array([[2/width,0,0,-1],[0,2/height,0,-1],[0,0,1,0],[0,0,0,1]],dtype="f4").T.copy()
    program["modelViewProjectionMatrix"].write(matrix.tobytes())
    program["colorMatrix"].write(np.eye(4,dtype="f4").tobytes())
    values = {"texUnit":0,"offset":0.0,"halfpixel":(.5/width,.5/height),
              "box":(width/2,height/2,width/2,height/2),"cornerRadius":(17.,17.,17.,17.),
              "opacity":1.,"blurSize":(float(width),float(height)), "useOklabSaturation":0,"saturation":1.,
              "tintStrength":0.0,"autoTintAlpha":0,"edgeSizePixels":20.,"refractionNormalPow":1.5,
              "refractionRGBFringing":.05,"refractionOffsetStrength":2.5,"refractionBevelIntensity":1.1,
              "physicallyBasedRefraction":1,"bodyRefraction":1,"bodyRefractionReach":28.,"bodyRefractionStrength":.25,
              "rimGlow":0,"rimSpecular":0,"edgeLighting":0,"glowStrength":0.}
    for key,value in values.items():
        if key in program:
            program[key].value = value
    def output(strength):
        program["refractionStrength"].value = strength
        fb.clear()
        vao.render(moderngl.TRIANGLE_STRIP)
        return np.frombuffer(fb.read(components=4,alignment=1),dtype="u1").reshape(height,width,4).copy()
    baseline, refracted = output(0.), output(.6)
    delta = np.abs(baseline[:,:,:3].astype("i2") - refracted[:,:,:3].astype("i2"))
    # Edge-band displacement must be substantial while the deep interior remains
    # unchanged. Verify the alpha mask does not move with refraction.
    edge = delta[3:24,32:-32]
    inner = delta[44:-44,64:-64]
    edge_mean = float(edge.mean())
    inner_mean = float(inner.mean())
    assert edge_mean > 5, f"No measurable edge refraction: {edge_mean}"
    assert inner_mean < 1, f"Interior should remain stable: {inner_mean}"
    assert np.array_equal(baseline[:,:,3], refracted[:,:,3]), "Refraction changed the glass mask"
    if image:
        from PIL import Image, ImageDraw
        # Demonstrates ONLY the actual shader render on a synthetic test texture.
        canvas = Image.new("RGB",(width+32,2*height+92),"#101722")
        draw = ImageDraw.Draw(canvas)
        draw.text((16,8),"STOCK SAMPLING — REFRACTION OFF",fill="white")
        canvas.paste(Image.fromarray(baseline[::-1]).convert("RGB"),(16,26))
        draw.text((16,height+40),"SNELL REFRACTION — IOR 1.6",fill="white")
        canvas.paste(Image.fromarray(refracted[::-1]).convert("RGB"),(16,height+58))
        canvas.save(image)
    print(f"GLSL compiled on {ctx.info['GL_RENDERER']}; edge mean delta={edge_mean:.2f}/255, interior={inner_mean:.2f}/255; alpha mask unchanged")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("sdf",type=Path)
    p.add_argument("--image",type=Path)
    a=p.parse_args()
    render(a.archive,a.sdf,a.image)
