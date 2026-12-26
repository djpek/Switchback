# Switchback for Blender: builds an exported road as a full, render-ready scene.
# Works as an add-on (Edit > Preferences > Add-ons > Install from Disk) or from the command line:
#   blender --python switchback_blender.py -- /path/to/road_blender.zip
bl_info = {"name": "Switchback Roads", "author": "Dj vrYT", "version": (1, 2, 0), "blender": (4, 2, 0), "location": "File > Import, and 3D View sidebar > Switchback", "description": "Builds real roads and city streets exported from Switchback", "category": "Import-Export"}
import bpy, json, math, os, sys, zipfile, tempfile, shutil
import numpy as np
from mathutils import Vector, Matrix

LOOKS = {
    "DAY": dict(label="Soft daylight", hdr="clear.hdr", env=1.7, fog=(.55, .64, .74), fogk=1.1, dist=1500, sun=4.2, sunc=(1, .94, .84), el=44, az=205, exp=.75, wet=.12),
    "MISTY": dict(label="Misty forest", hdr="overcast.hdr", env=1.5, fog=(.36, .395, .42), fogk=.95, dist=330, sun=0, exp=.35, wet=1.0),
    "OVERCAST": dict(label="Overcast", hdr="overcast.hdr", env=2.3, fog=(.50, .54, .58), fogk=1.35, dist=1500, sun=0, exp=.2, wet=.55),
    "GOLDEN": dict(label="Golden hour", hdr="golden.hdr", env=.75, fog=(.62, .50, .40), fogk=.8, dist=900, sun=5.0, sunc=(1, .66, .38), el=13, az=235, exp=-.2, wet=.15),
    "CLEAR": dict(label="Clear day", hdr="clear.hdr", env=.7, fog=(.45, .58, .75), fogk=.8, dist=5200, sun=4.2, sunc=(1, .95, .87), el=46, az=150, exp=-.35, wet=0.),
}

# ---------------------------------------------------------------- node helpers
def link(nt, a, b): nt.links.new(a, b)
def node(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items(): setattr(n, k, v)
    return n
def math_(nt, op, a, b=None, clamp=False):
    n = node(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if v is None: continue
        if hasattr(v, "links"): link(nt, v, n.inputs[i])
        else: n.inputs[i].default_value = v
    return n.outputs[0]
def mix(nt, f, a, b, typ="MIX"):
    n = node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=typ)
    for i, v in ((0, f), (6, a), (7, b)):
        if hasattr(v, "links"): link(nt, v, n.inputs[i])
        else: n.inputs[i].default_value = v if i == 0 else (*v, 1) if len(v) == 3 else v
    return n.outputs[2]

class Builder:
    def __init__(s, folder):
        s.f = folder; s.J = json.load(open(os.path.join(folder, "scene.json"))); s.B = np.memmap(os.path.join(folder, "scene.bin"), np.uint8, "r"); s.im = {}; s.M = {}
        s.root = bpy.data.collections.new(s.J["name"]); bpy.context.scene.collection.children.link(s.root); s.cols = {}
    def arr(s, a, t): return np.frombuffer(s.B, t, a[1], a[0])
    def col(s, n):
        if n not in s.cols: c = bpy.data.collections.new(n); s.root.children.link(c); s.cols[n] = c
        return s.cols[n]
    def img(s, n, data=False):
        if n not in s.im:
            i = bpy.data.images.load(os.path.join(s.f, "textures", n), check_existing=False); i.pack(); s.im[n] = i
            if data: i.colorspace_settings.name = "Non-Color"
        return s.im[n]
    def tex(s, nt, n, vec=None, data=False, box=False):
        t = node(nt, "ShaderNodeTexImage", image=s.img(n, data))
        if box: t.projection = "BOX"; t.projection_blend = .3
        if vec is not None: link(nt, vec, t.inputs[0])
        return t
    # ---------------------------------------------------------------- shared settings: one node group drives the weather of every material
    def groups(s):
        g = s.fog = bpy.data.node_groups.new("SB weather", "ShaderNodeTree"); g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader"); g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader"); g.interface.new_socket("Wet", in_out="OUTPUT", socket_type="NodeSocketFloat")
        i, o = node(g, "NodeGroupInput"), node(g, "NodeGroupOutput"); cd = node(g, "ShaderNodeCameraData"); lp = node(g, "ShaderNodeLightPath"); v = lambda n, x: (lambda q: (setattr(q, "name", n), setattr(q, "label", n), setattr(q.outputs[0], "default_value", x), q)[-1])(node(g, "ShaderNodeValue"))
        dist, wet, st = v("Fog distance", 175), v("Wetness", 1), v("Fog brightness", .6); c = node(g, "ShaderNodeRGB"); c.name = c.label = "Fog colour"; link(g, wet.outputs[0], o.inputs[1])
        d = math_(g, "MAXIMUM", math_(g, "SUBTRACT", cd.outputs[1], 6.), 0.); e = math_(g, "EXPONENT", math_(g, "MULTIPLY", math_(g, "DIVIDE", d, dist.outputs[0]), -1.)); f = math_(g, "MULTIPLY", math_(g, "SUBTRACT", 1., e), lp.outputs[0]); em = node(g, "ShaderNodeEmission"); link(g, c.outputs[0], em.inputs[0]); link(g, st.outputs[0], em.inputs[1]); m = node(g, "ShaderNodeMixShader"); link(g, f, m.inputs[0]); link(g, i.outputs[0], m.inputs[1]); link(g, em.outputs[0], m.inputs[2]); link(g, m.outputs[0], o.inputs[0])
    def new(s, name, surface=None):
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); s.M[name] = m
        if surface: m["lmu_surface"] = surface
        return m, nt, b
    def finish(s, m, nt, b, alpha=None):
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); g = node(nt, "ShaderNodeGroup"); g.node_tree = s.fog; link(nt, b.outputs[0], g.inputs[0]); r = g.outputs[0]
        if alpha is not None: t = node(nt, "ShaderNodeBsdfTransparent"); x = node(nt, "ShaderNodeMixShader"); link(nt, alpha, x.inputs[0]); link(nt, t.outputs[0], x.inputs[1]); link(nt, r, x.inputs[2]); r = x.outputs[0]; m.surface_render_method = "DITHERED"
        link(nt, r, out.inputs[0]); return g
    def normal(s, nt, b, col, k=1.): n = node(nt, "ShaderNodeNormalMap"); n.inputs[0].default_value = k; link(nt, col, n.inputs[1]); link(nt, n.outputs[0], b.inputs["Normal"])
    def materials(s):
        s.groups(); uv = lambda nt, n: node(nt, "ShaderNodeUVMap", uv_map=n).outputs[0]; att = lambda nt, n: node(nt, "ShaderNodeVertexColor", layer_name=n).outputs[0]
        m, nt, b = s.new("asphalt road", "road"); w = node(nt, "ShaderNodeGroup"); w.node_tree = s.fog; wet = w.outputs[1]; at = s.tex(nt, "asphalt.webp", uv(nt, "uv")).outputs[0]; bw = node(nt, "ShaderNodeRGBToBW"); link(nt, at, bw.inputs[0]); gr = math_(nt, "MINIMUM", math_(nt, "POWER", math_(nt, "DIVIDE", bw.outputs[0], .047), .95), 3.4); base = mix(nt, 1., mix(nt, 1., at, gr, "MULTIPLY"), att(nt, "c"), "MULTIPLY"); hs = node(nt, "ShaderNodeHueSaturation"); link(nt, base, hs.inputs["Color"]); link(nt, math_(nt, "SUBTRACT", 1.8, math_(nt, "MULTIPLY", wet, .8)), hs.inputs["Value"]); link(nt, hs.outputs[0], b.inputs["Base Color"]); sp = node(nt, "ShaderNodeSeparateColor"); link(nt, s.tex(nt, "road_r.webp", uv(nt, "uv2"), True).outputs[0], sp.inputs[0]); f = node(nt, "ShaderNodeMix"); link(nt, math_(nt, "ADD", .35, math_(nt, "MULTIPLY", wet, .65)), f.inputs[0]); f.inputs[2].default_value = .86; link(nt, sp.outputs[1], f.inputs[3]); link(nt, math_(nt, "ADD", f.outputs[0], math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", 1., gr), .10), True), b.inputs["Roughness"]); nm = node(nt, "ShaderNodeNormalMap"); nm.inputs[0].default_value = 1.3; link(nt, s.tex(nt, "asphalt_n.webp", uv(nt, "uv"), True).outputs[0], nm.inputs[1]); bp = node(nt, "ShaderNodeBump"); bp.inputs["Strength"].default_value = .5; bp.inputs["Distance"].default_value = .004; link(nt, gr, bp.inputs["Height"]); link(nt, nm.outputs[0], bp.inputs["Normal"]); link(nt, bp.outputs[0], b.inputs["Normal"]); s.finish(m, nt, b)
        # ground: four scanned layers blended by real slope, forest and distance to the road
        for name, surf in (("verge soil", "dirt"), ("terrain ground", "grass")):
            m, nt, b = s.new(name, surf); geo = node(nt, "ShaderNodeNewGeometry").outputs[0]; sc = lambda k: (lambda v: (setattr(v.inputs[3], "default_value", 1 / k), link(nt, geo, v.inputs[0]), v.outputs[0])[-1])(node(nt, "ShaderNodeVectorMath", operation="SCALE")); wt = node(nt, "ShaderNodeSeparateColor"); link(nt, att(nt, "w"), wt.inputs[0])
            nz = node(nt, "ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = .16; nz.inputs["Detail"].default_value = 4; link(nt, geo, nz.inputs[0]); fine = node(nt, "ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 2.6; fine.inputs["Detail"].default_value = 5; link(nt, geo, fine.inputs[0])
            sharp = lambda f: (lambda r: (link(nt, math_(nt, "ADD", f, math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", fine.outputs[0], .5), .9)), r.inputs[0]), setattr(r.inputs[1], "default_value", .36), setattr(r.inputs[2], "default_value", .62), r.outputs[0])[-1])(node(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")); W = [sharp(wt.outputs[k]) for k in range(3)]
            c = s.tex(nt, "needles.webp", sc(2), box=True).outputs[0]; ms = node(nt, "ShaderNodeHueSaturation"); ms.inputs["Hue"].default_value = .575; ms.inputs["Value"].default_value = .95; ms.inputs["Saturation"].default_value = .8; link(nt, s.tex(nt, "moss.webp", sc(2.1), box=True).outputs[0], ms.inputs["Color"]); c = mix(nt, W[0], c, ms.outputs[0]); rt = s.tex(nt, "rock.webp", sc(2.3), box=True).outputs[0]; rs = node(nt, "ShaderNodeMapRange"); link(nt, fine.outputs[0], rs.inputs[0]); [setattr(rs.inputs[k], "default_value", v) for k, v in ((1, .3), (2, .7), (3, .6), (4, 1.1))]; rk = mix(nt, 1., rt, rs.outputs[0], "MULTIPLY"); c = mix(nt, W[1], c, rk); c = mix(nt, W[2], c, s.tex(nt, "gravel.webp", sc(2.4), box=True).outputs[0]); r = node(nt, "ShaderNodeMapRange"); link(nt, nz.outputs[0], r.inputs[0])
            for k, v in ((1, .3), (2, .7), (3, .6), (4, 1.2)): r.inputs[k].default_value = v
            c = mix(nt, 1., c, r.outputs[0], "MULTIPLY"); cd = node(nt, "ShaderNodeCameraData"); fr = node(nt, "ShaderNodeMapRange"); fr.inputs[1].default_value = 130; fr.inputs[2].default_value = 280; link(nt, cd.outputs[1], fr.inputs[0]); c = mix(nt, fr.outputs[0], c, att(nt, "c")); link(nt, c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .92; b.inputs["Specular IOR Level"].default_value = .3
            n = mix(nt, W[1], s.tex(nt, "needles_n.webp", sc(2), True, True).outputs[0], s.tex(nt, "rock_n.webp", sc(2.3), True, True).outputs[0]); nm = node(nt, "ShaderNodeNormalMap"); nm.inputs[0].default_value = 1.2; link(nt, n, nm.inputs[1]); bp = node(nt, "ShaderNodeBump"); bp.inputs["Strength"].default_value = .8; bp.inputs["Distance"].default_value = .30; rb = node(nt, "ShaderNodeRGBToBW"); link(nt, rt, rb.inputs[0]); link(nt, math_(nt, "MULTIPLY", math_(nt, "ADD", fine.outputs[0], math_(nt, "MULTIPLY", rb.outputs[0], 1.6)), math_(nt, "ADD", W[1], .30)), bp.inputs["Height"]); link(nt, nm.outputs[0], bp.inputs["Normal"]); link(nt, bp.outputs[0], b.inputs["Normal"]); s.finish(m, nt, b)
        for name, t, c, ro, al in (("road_lines white", "paint.webp", (.62, .60, .52), .6, 1), ("road_lines yellow", "paint.webp", (.66, .35, .025), .55, 1), ("needle decal", "litter.webp", (.8, .8, .8), .92, 1), ("loose needle decal", "loose.webp", (.75, .75, .75), .9, 1), ("crack decal", "cracks.webp", (1, 1, 1), .5, .75)):
            m, nt, b = s.new(name); t = s.tex(nt, t, uv(nt, "uv")); link(nt, mix(nt, 1., t.outputs[0], c, "MULTIPLY"), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = ro; s.finish(m, nt, b, math_(nt, "MULTIPLY", t.outputs[1], al)); m.surface_render_method = "BLENDED"
        m, nt, b = s.new("guardrail metal", "metal"); link(nt, s.tex(nt, "steel.webp", uv(nt, "uv")).outputs[0], b.inputs["Base Color"]); q = node(nt, "ShaderNodeSeparateColor"); link(nt, s.tex(nt, "steel_r.webp", uv(nt, "uv"), True).outputs[0], q.inputs[0]); link(nt, q.outputs[1], b.inputs["Roughness"]); link(nt, q.outputs[2], b.inputs["Metallic"]); s.finish(m, nt, b)
        s.city(uv, att)
        for d in s.J["materials"]:
            m, nt, b = s.new(d["name"]); at = node(nt, "ShaderNodeAttribute", attribute_name="tint", attribute_type="INSTANCER"); col = att(nt, "c")
            if d.get("map"): t = s.tex(nt, d["map"], uv(nt, "uv")); col = mix(nt, 1., t.outputs[0], col, "MULTIPLY")
            col = mix(nt, 1., mix(nt, 1., col, d["color"], "MULTIPLY"), at.outputs[2], "MULTIPLY"); link(nt, col, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = d["rough"]; b.inputs["Specular IOR Level"].default_value = .25
            if d.get("nmap"): s.normal(nt, b, s.tex(nt, d["nmap"], uv(nt, "uv"), True).outputs[0], 1.4)
            if d.get("leaf"):
                tr = node(nt, "ShaderNodeBsdfTranslucent"); link(nt, mix(nt, 1., col, (1.25, 1.35, .6), "MULTIPLY"), tr.inputs[0]); mx = node(nt, "ShaderNodeMixShader"); mx.inputs[0].default_value = .30; link(nt, b.outputs[0], mx.inputs[1]); link(nt, tr.outputs[0], mx.inputs[2]); s.finish(m, nt, mx, math_(nt, "GREATER_THAN", t.outputs[1], .42))
            elif d.get("cut"): s.finish(m, nt, b, math_(nt, "GREATER_THAN", t.outputs[1], .5))
            else: s.finish(m, nt, b)
    def city(s, uv, att):
        if not any(e["mat"].startswith("c_") for e in s.J["meshes"]): return
        for k, surf, nm in (("brick", None, 1), ("stone", None, 1), ("conc", None, 1), ("glass", None, 0), ("shop", None, 0), ("roof", None, 0), ("walk", "road", 0)):
            m, nt, b = s.new("sidewalk" if k == "walk" else f"building {k}", surf); t = s.tex(nt, f"c_{k}.webp", uv(nt, "uv")).outputs[0]; tint = att(nt, "c")
            if k in ("roof", "walk"): link(nt, mix(nt, 1., t, tint, "MULTIPLY"), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .88
            else:
                q = node(nt, "ShaderNodeSeparateColor"); link(nt, s.tex(nt, f"c_{k}_r.webp", uv(nt, "uv"), True).outputs[0], q.inputs[0]); pane = node(nt, "ShaderNodeMapRange"); link(nt, q.outputs[1], pane.inputs[0]); [setattr(pane.inputs[a], "default_value", v) for a, v in ((1, .15), (2, .45), (3, 1.), (4, 0.))]
                full = mix(nt, 1., t, tint, "MULTIPLY"); link(nt, full if k == "glass" else mix(nt, pane.outputs[0], full, t), b.inputs["Base Color"]); link(nt, q.outputs[1], b.inputs["Roughness"]); link(nt, q.outputs[2], b.inputs["Metallic"])
            if nm: s.normal(nt, b, s.tex(nt, f"c_{k}_n.webp", uv(nt, "uv"), True).outputs[0], 1.)
            s.finish(m, nt, b)
        m, nt, b = s.new("building collision", "metal"); b.inputs["Base Color"].default_value = (.1, .1, .1, 1); s.finish(m, nt, b)
    # ---------------------------------------------------------------- meshes
    def mesh(s, name, P, I, uv=None, uv2=None, c=None, w=None, N=None, mats=(), mi=None):
        me = bpy.data.meshes.new(name); n = len(P); I = np.asarray(I, "i4"); me.vertices.add(n); me.vertices.foreach_set("co", P.astype("f4").ravel()); me.loops.add(I.size); me.loops.foreach_set("vertex_index", I.ravel()); me.polygons.add(I.size // 3); me.polygons.foreach_set("loop_start", np.arange(0, I.size, 3, dtype="i4"))
        for k, u in (("uv", uv), ("uv2", uv2)):
            if u is not None: me.uv_layers.new(name=k).data.foreach_set("uv", u.reshape(-1, 2)[I.ravel()].astype("f4").ravel())
        for k, v in (("c", c), ("w", w)):
            if v is not None: a = me.color_attributes.new(k, "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[v[:, :3], np.ones(n)].astype("f4").ravel())
        for m in mats: me.materials.append(m)
        if mi is not None: me.polygons.foreach_set("material_index", mi.astype("i4"))
        me.polygons.foreach_set("use_smooth", np.ones(I.size // 3, bool)); me.update()
        if N is not None: me.normals_split_custom_set_from_vertices(N.astype("f4").tolist())
        return me
    def add(s, name, me, col): o = bpy.data.objects.new(name, me); s.col(col).objects.link(o); return o
    def ground(s):
        MAP = {"asphalt": ("asphalt road", "main_road", "Road and ground"), "paint_white": ("road_lines white", "road_lines", "Road details"), "paint_yellow": ("road_lines yellow", "road_lines", "Road details"), "litter": ("needle decal", "needle decal", "Road details"), "loose": ("loose needle decal", "needle decal", "Road details"), "cracks": ("crack decal", "crack decal", "Road details"), "steel": ("guardrail metal", "guardrail", "Road and ground")}
        for k in ("brick", "stone", "conc", "glass", "shop", "roof"): MAP["c_" + k] = (f"building {k}", f"building {k}", "Buildings")
        MAP["c_base"] = ("sidewalk", "building base", "Buildings"); MAP["c_walk"] = ("sidewalk", "sidewalk", "Road and ground"); MAP["wallcol"] = ("building collision", "building collision", "Road and ground")
        G = {}
        for e in s.J["meshes"]:
            if e["mat"] == "c_walk" and e["name"].startswith("building"): e["mat"] = "c_base"
            if e["mat"] == "ground": k = ("verge soil", "verge", "Road and ground") if e["name"] in ("verge", "tree pit") else ("terrain ground", "lawn", "Road and ground") if e["name"] == "lawn" else ("terrain ground", "terrain", "Road and ground") if (e.get("ring") or 0) < 2 else ("terrain ground", "terrain far", "Backdrop") if e["ring"] < 5 else ("terrain ground", "far hills", "Backdrop")
            else: k = MAP[e["mat"]]
            G.setdefault((*k, "" if k[1] in ("main_road", "far hills", "terrain far") else e["part"]), []).append(e)
        for (mat, name, col, part), E in G.items():
            P, U, U2, C, W, I, off = [], [], [], [], [], [], 0
            for e in E:
                p = s.arr(e["p"], "f4").reshape(-1, 3); n = len(p); P.append(p); U.append(s.arr(e["uv"], "f4")); I.append(s.arr(e["i"], "u4").astype("i8") + off); off += n
                if "uv2" in e: U2.append(s.arr(e["uv2"], "f4"))
                if "c" in e: C.append((s.arr(e["c"], "u1").reshape(-1, 3) / 255.) ** 2 * 1.6)
                if "w" in e: w = s.arr(e["w"], "u1").reshape(-1, 4) / 255.; W.append((w / np.maximum(np.cumsum(w, 1), 1e-4))[:, 1:])
            n = off; C = np.concatenate(C) if C and sum(map(len, C)) == n else np.full((n, 3), .03) if mat in ("verge soil", "terrain ground") else None
            o = s.add(name, s.mesh(name, np.concatenate(P), np.concatenate(I), np.concatenate(U), np.concatenate(U2) if U2 else None, C, np.concatenate(W) if W else None, mats=[s.M[mat]]), col); sf = s.M[mat].get("lmu_surface")
            if sf: o["lmu_surface"] = sf
    # ---------------------------------------------------------------- scattered models
    def lib(s, id, l):
        L = s.J["models"][id][l]; P, N, U, C, I, mi, off, mats = [], [], [], [], [], [], 0, []
        for k, q in enumerate(L):
            p = s.arr(q["p"], "f4").reshape(-1, 3); P.append(np.c_[p[:, 0], -p[:, 2], p[:, 1]]); n = s.arr(q["n"], "f4").reshape(-1, 3); N.append(np.c_[n[:, 0], -n[:, 2], n[:, 1]]); U.append(s.arr(q["u"], "f4")); C.append(s.arr(q["c"], "f4").reshape(-1, 3)); i = s.arr(q["i"], "u4"); I.append(i.astype("i8") + off); mi.append(np.full(len(i) // 3, k)); off += len(p); mats.append(s.M[q["mat"]])
        return s.mesh(f"{id} L{l}", np.concatenate(P), np.concatenate(I), np.concatenate(U), None, np.concatenate(C), None, np.concatenate(N), mats, np.concatenate(mi))
    def scatter(s, name, col, items, prefix, far=None):
        ids = sorted({a[0] for a in items}); nl = max(len(s.J["models"][i]) for i in ids); cols = []
        for l in range(nl):
            c = bpy.data.collections.new(f"{name} library L{l}"); c.use_fake_user = True; cols.append(c)
            for k, i in enumerate(ids): o = bpy.data.objects.new(f"{prefix} {k:03d} {i} L{l}", s.lib(i, min(l, len(s.J["models"][i]) - 1))); c.objects.link(o)
        n = len(items); me = bpy.data.meshes.new(name); me.vertices.add(n); me.vertices.foreach_set("co", np.array([a[1:4] for a in items], "f4").ravel())
        for k, t, v in (("sp", "INT", [ids.index(a[0]) for a in items]), ("rot", "FLOAT", [a[4] for a in items]), ("sc", "FLOAT", [a[5] for a in items]), ("tint", "FLOAT", [a[6] for a in items]), ("rd", "FLOAT", [a[7] for a in items])): me.attributes.new(k, t, "POINT").data.foreach_set("value", np.array(v, "i4" if t == "INT" else "f4"))
        o = s.add(name, me, col); s.scat.append((o, {m: s.nodes(f"SB {name} {m.lower()}", cols, m, far) for m in ("DRIVE", "RENDER")})); o.modifiers.new("Scatter", "NODES"); return o
    def nodes(s, name, cols, mode, far):
        g = bpy.data.node_groups.new(name, "GeometryNodeTree"); g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"); i, o = node(g, "NodeGroupInput"), node(g, "NodeGroupOutput"); at = lambda n, t: (lambda q: (setattr(q.inputs[0], "default_value", n), q.outputs[0])[-1])(node(g, "GeometryNodeInputNamedAttribute", data_type=t)); j = node(g, "GeometryNodeJoinGeometry"); eu = node(g, "ShaderNodeCombineXYZ"); link(g, at("rot", "FLOAT"), eu.inputs[2])
        if mode == "RENDER": ob = node(g, "GeometryNodeObjectInfo", transform_space="RELATIVE"); link(g, node(g, "GeometryNodeInputActiveCamera").outputs[0], ob.inputs[0]); v = node(g, "ShaderNodeVectorMath", operation="DISTANCE"); link(g, node(g, "GeometryNodeInputPosition").outputs[0], v.inputs[0]); link(g, ob.outputs["Location"], v.inputs[1]); d = v.outputs[1]; D = [48, 115, 230, far or 1e9]
        else: d = at("rd", "FLOAT"); lng = len(s.J["path"]) > 6000; D = ([-1, -1, .45, .45] if lng else [-1, -1, .9, .9]) if far and far < 70 else [-1, 2.2, 6, 34 if len(s.J["path"]) > 12000 else 48] if lng else [-1, 3.6, 13, 1e9]
        if len(cols) == 1: D = [-1 if mode == "DRIVE" and far and far < 100 and len(s.J["path"]) > 6000 else 3.2 if mode == "DRIVE" and far == 200 and len(s.J["path"]) > 6000 else far or 1e9 if mode == "RENDER" else -1 if far and far < 50 else 1.6 if far and far < 70 else 2.5 if far == 90 else 900]
        lo = -1e9
        for l, c in enumerate(cols):
            hi = D[l]
            if hi <= lo or hi <= 0: continue
            sel = math_(g, "MULTIPLY", math_(g, "GREATER_THAN", d, lo), math_(g, "LESS_THAN", d, hi)) if hi < 1e8 or lo > -1e8 else None; lo = hi - 1e-4; ci = node(g, "GeometryNodeCollectionInfo"); ci.inputs[0].default_value = c; ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True; q = node(g, "GeometryNodeInstanceOnPoints"); q.inputs["Pick Instance"].default_value = True; link(g, i.outputs[0], q.inputs["Points"]); link(g, ci.outputs[0], q.inputs["Instance"]); link(g, at("sp", "INT"), q.inputs["Instance Index"]); link(g, at("sc", "FLOAT"), q.inputs["Scale"]); link(g, eu.outputs[0], q.inputs["Rotation"])
            if sel is not None: link(g, sel, q.inputs["Selection"])
            link(g, q.outputs[0], j.inputs[0])
        link(g, j.outputs[0], o.inputs[0]); return g
    def plants(s):
        s.scat = []; A = s.J["inst"]; pick = lambda *k: [a for a in A if a[8] in k]
        for name, col, kinds, prefix, far in (("trees", "Forest", ("tree",), "tree", None), ("foliage ferns", "Forest", ("fern",), "foliage", 90), ("rocks", "Forest", ("rock", "log", "stump"), "rock", 200), ("foliage grass", "Forest", ("grass", "under"), "foliage", 60), ("needle decal twigs", "Forest", ("twig", "pebble"), "needle decal", 45), ("guardrail posts", "Road and ground", ("post",), "guardrail post", None), ("signs", "Road details", ("sign", "chevron"), "sign", None), ("street furniture", "Road and ground", ("prop",), "street lamp", None), ("needle decal 3d", "Road details", ("clump",), "needle decal clump", 26)):
            P = pick(*kinds)
            if P: s.scatter(name, col, P, prefix, far)
        # slim posts hidden inside the real trunks near the road, so a car can hit a tree without the leaves counting
        T = [a for a in A if a[8] == "tree" and a[7] < 26 and a[5] * s.J["heights"][a[0]] > 5]
        if T:
            V, F = [], []
            for a in T:
                b = len(V); r = .13
                for z in (-.3, 3.2): V += [(a[1] + r * math.cos(q * 1.5708), a[2] + r * math.sin(q * 1.5708), a[3] + z) for q in range(4)]
                F += [(b + q, b + (q + 1) % 4, b + 4 + (q + 1) % 4, b + 4 + q) for q in range(4)]
            me = bpy.data.meshes.new("trunk collision"); me.from_pydata(V, [], F); m, nt, b = s.new("trunk collision wood"); s.finish(m, nt, b); b.inputs["Base Color"].default_value = (.05, .04, .03, 1); me.materials.append(m); s.add("trunk collision", me, "Road and ground")
    def camera(s):
        sc = bpy.context.scene; P = np.array(s.J["path"]); c = bpy.data.cameras.new("Road camera"); c.lens = 28; c.clip_end = 12000; c.clip_start = .05; o = bpy.data.objects.new("Road camera", c); s.col("Cameras and light").objects.link(o); sc.camera = o; sp = 13.; fps = sc.render.fps = 30; n = min(int((len(P) - 45) / sp * fps), 9000); step = 6; sd = 1 if s.J["left"] else -1; prev = None
        for f in range(0, n, step):
            t = 6 + f / fps * sp; g = lambda x: P[min(len(P) - 1, max(0, int(x)))] * (1 - x % 1) + P[min(len(P) - 1, int(x) + 1)] * (x % 1); a, b = g(t), g(t + 17); e = (min(1.6, a[6] * .3) if s.J.get("oneway") else min(a[6] * .5, 1.9) if a[6] > 6 else a[6] * .5) * sd if s.J.get("city") else a[6] * .5 * sd; o.location = (a[0] - a[4] * e, a[1] + a[3] * e, a[2] + 1.18 - e * a[7]); q = Vector((b[0] - b[4] * e * .7, b[1] + b[3] * e * .7, b[2] + 1.2)) - o.location; r = q.to_track_quat("-Z", "Y").to_euler("XYZ", prev) if prev else q.to_track_quat("-Z", "Y").to_euler(); prev = r; o.rotation_euler = r; o.keyframe_insert("location", frame=f + 1); o.keyframe_insert("rotation_euler", frame=f + 1)
        sc.frame_start = 1; sc.frame_end = max(2, n - step); sc.frame_set(1); sc.cursor.location = Vector(P[min(20, len(P) - 1)][:3])
    def light(s):
        l = bpy.data.lights.new("Sun", "SUN"); l.angle = .009; o = bpy.data.objects.new("Sun", l); s.col("Cameras and light").objects.link(o); w = bpy.data.worlds.new("Switchback sky"); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND"); e = node(nt, "ShaderNodeTexEnvironment"); e.name = "Sky"; link(nt, e.outputs[0], bg.inputs[0])
        for k in sorted({v["hdr"] for v in LOOKS.values()}): i = bpy.data.images.load(os.path.join(s.f, "textures", k)); i.name = k; i.pack(); i.use_fake_user = True
    def run(s):
        s.materials(); s.ground(); s.plants(); s.camera(); s.light(); sc = bpy.context.scene; r = sc.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = 1920, 1080; c = sc.cycles; c.samples = 160; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = True; c.max_bounces = 6; c.diffuse_bounces = 3; c.transparent_max_bounces = 48; c.preview_samples = 24; r.use_motion_blur = True; r.motion_blur_shutter = .4; r.use_persistent_data = True; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
        for v in bpy.context.view_layer.layer_collection.children: pass
        for o, g in s.scat: o["sb_drive"] = g["DRIVE"].name; o["sb_render"] = g["RENDER"].name; [setattr(x, "use_fake_user", True) for x in g.values()]
        sc["sb_long"] = len(s.J["path"]) > 6000; sc["sb_city"] = bool(s.J.get("city")); set_mode("RENDER"); set_look("DAY"); sc["switchback"] = s.J["name"]; return s.root

def set_mode(m):
    for o in bpy.data.objects:
        if "sb_drive" in o: o.modifiers["Scatter"].node_group = bpy.data.node_groups[o["sb_drive" if m == "DRIVE" else "sb_render"]]
    sc = bpy.context.scene; sc["sb_mode"] = m
    for a in [a for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == "VIEW_3D"]:
        a.spaces[0].clip_end = 2500 if m == "DRIVE" and sc.get("sb_long") else 6000; a.spaces[0].clip_start = .05
    if m == "DRIVE": sc.eevee.taa_samples = 1; sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in {e.identifier for e in type(sc.render).bl_rna.properties["engine"].enum_items} else "BLENDER_EEVEE_NEXT"
    else: sc.render.engine = "CYCLES"
def set_look(k):
    L = LOOKS[k]; sc = bpy.context.scene; n = bpy.data.node_groups["SB weather"].nodes; town = bool(sc.get("sb_city")); n["Fog distance"].outputs[0].default_value = L["dist"] * (2.2 if town else 1); n["Wetness"].outputs[0].default_value = L["wet"]; n["Fog brightness"].outputs[0].default_value = L["fogk"]; n["Fog colour"].outputs[0].default_value = (*L["fog"], 1); nt = sc.world.node_tree; nt.nodes["Sky"].image = bpy.data.images[L["hdr"]]; next(x for x in nt.nodes if x.type == "BACKGROUND").inputs[1].default_value = L["env"]; s = next((o for o in bpy.data.objects if o.type == "LIGHT" and o.name.startswith("Sun")), None); sc.view_settings.exposure = L["exp"] - (.55 if town and L["sun"] else 0); sc["sb_look"] = k
    if s:
        s.data.energy = L["sun"]; s.hide_render = s.hide_viewport = not L["sun"]
        if L["sun"]: s.data.color = L["sunc"]; a, e = math.radians(L["az"]), math.radians(L["el"]); s.rotation_euler = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))).to_track_quat("Z", "Y").to_euler()

def build(path):
    tmp = None
    if os.path.isfile(path):
        tmp = tempfile.mkdtemp(prefix="switchback_")
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n in ("scene.json", "scene.bin") or (n.startswith("textures/") and ".." not in n and n.count("/") == 1): z.extract(n, tmp)
        path = tmp
    try:
        b = Builder(path); r = b.run(); b.B = None; return r
    finally:
        if tmp: shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- interface
class SB_OT_import(bpy.types.Operator):
    bl_idname = "switchback.load"; bl_label = "Open Switchback road"; bl_description = "Build a road exported from Switchback"; bl_options = {"REGISTER", "UNDO"}
    filepath: bpy.props.StringProperty(subtype="FILE_PATH"); filter_glob: bpy.props.StringProperty(default="*.zip", options={"HIDDEN"})
    def invoke(self, ctx, e): ctx.window_manager.fileselect_add(self); return {"RUNNING_MODAL"}
    def execute(self, ctx):
        try: build(self.filepath)
        except (KeyError, zipfile.BadZipFile, FileNotFoundError) as e: self.report({"ERROR"}, f"This isn't a Switchback Blender export: {e}"); return {"CANCELLED"}
        for a in ctx.screen.areas:
            if a.type == "VIEW_3D": a.spaces[0].region_3d.view_perspective = "CAMERA"
        return {"FINISHED"}
class SB_OT_mode(bpy.types.Operator):
    bl_idname = "switchback.mode"; bl_label = "Switch detail"; bl_options = {"REGISTER", "UNDO"}; mode: bpy.props.StringProperty()
    def execute(self, ctx): set_mode(self.mode); return {"FINISHED"}
class SB_OT_look(bpy.types.Operator):
    bl_idname = "switchback.look"; bl_label = "Change weather and light"; bl_options = {"REGISTER", "UNDO"}; look: bpy.props.StringProperty()
    def execute(self, ctx): set_look(self.look); return {"FINISHED"}
class SB_PT_panel(bpy.types.Panel):
    bl_label = "Switchback"; bl_idname = "SB_PT_panel"; bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Switchback"
    def draw(self, ctx):
        l, sc = self.layout, ctx.scene; l.operator("switchback.load", icon="IMPORT")
        if "switchback" not in sc: return
        l.label(text="Detail"); r = l.row(align=True)
        for m, t in (("DRIVE", "Light, to drive"), ("RENDER", "Full, to render")): r.operator("switchback.mode", text=t, depress=sc.get("sb_mode") == m).mode = m
        l.label(text="Weather and light"); c = l.column(align=True)
        for k, v in LOOKS.items(): c.operator("switchback.look", text=v["label"], depress=sc.get("sb_look") == k).look = k
        n = bpy.data.node_groups.get("SB weather")
        if n: c = l.column(align=True); c.prop(n.nodes["Fog distance"].outputs[0], "default_value", text="Fog distance"); c.prop(n.nodes["Wetness"].outputs[0], "default_value", text="Wet road")
CL = (SB_OT_import, SB_OT_mode, SB_OT_look, SB_PT_panel)
def _menu(self, ctx): self.layout.operator("switchback.load", text="Switchback road (.zip)")
def register():
    for c in CL: bpy.utils.register_class(c)
    bpy.types.TOPBAR_MT_file_import.append(_menu)
def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(_menu)
    for c in reversed(CL): bpy.utils.unregister_class(c)
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    try: register()
    except ValueError: pass
    if a:
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        build(a[0])
        if len(a) > 1: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a[1]), compress=True)
