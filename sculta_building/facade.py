"""Serialize Blender facade parameters into the modular Sculta recipe."""
import math
from pathlib import Path

TEMPLATE = Path(__file__).with_name("facade-agnostic.sculta")
MARKER = "# The parameter/output section below is the only section replaced by the bridge."
STYLES = {"roman-umbertine":0,"contemporary":1}
SHAPES = {"rectangular":0,"round_arch":1,"segmental_arch":2}
DECOR = {"none":0,"triangular_pediment":1,"curved_pediment":2}
PAR = {"iron":0,"stone_balustrade":1,"solid_masonry":2,"none":3}


def literal(value):
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, (int,float)):
        if not math.isfinite(value):
            raise ValueError("Non-finite number")
        return f"{value:.12g}"
    if isinstance(value, tuple):
        return "(" + ",".join(map(literal,value)) + ")"
    if isinstance(value, list):
        return "[" + ",".join(map(literal,value)) + "]"
    raise TypeError(value)


def generate(config):
    # Connected roof terraces may contain several independent straight fronts.
    # Compile each front's floors together, as the Blender facade editor does,
    # so the Sculta macro limit is not consumed by unrelated front bindings.
    paths = config.get("facades", [])
    if (any(p.get("roof_terrace") for p in paths)
            and not config.get("connections") and "composition_grid" not in config
            and all("points" in p and not any(k in p for k in ("align_to", "setback"))
                    for p in paths)):
        fronts = {}
        for path in paths:
            fronts.setdefault(tuple(tuple(p) for p in path["points"]), []).append(path)
        if len(fronts) > 1:
            parts, counts = {}, {}
            for front in fronts.values():
                for name, code in generate({**config, "facades": front}).items():
                    group = name.rsplit("_", 1)[0]
                    index = counts.get(group, 0)
                    counts[group] = index + 1
                    parts[f"{group}_{index}"] = code
            return parts
    if "composition_grid" in config:
        try:
            from .composition_grid import resolve_grid
        except ImportError:
            from composition_grid import resolve_grid
        config = resolve_grid(config)
    style = config.get("style","roman-umbertine")
    style_id = STYLES[style]
    thickness = config.get("wall_thickness",0.45)
    if thickness <= 0:
        raise ValueError("Wall thickness must be positive")
    source = TEMPLATE.read_text().split(MARKER)[0]
    for module in ("facade-stonework.sculta","facade-orders.sculta","facade-balconies.sculta","facade-corners.sculta","facade-shutters.sculta"):
        source += "\n"+TEMPLATE.with_name(module).read_text()+"\n"
    seed=config.get("shutter_seed")
    if seed is not None and (not isinstance(seed,int) or isinstance(seed,bool)):
        raise ValueError("Shutter seed must be an integer")
    lines = [source, "# Input supplied by the Blender bridge",f"# Style: {style}",
             "_style="+str(style_id),"_th="+literal(thickness),
             "_wc="+(literal(tuple(config["wall_color"])) if "wall_color" in config else "style_wall(_style)"),
             "_tc="+(literal(tuple(config["trim_color"])) if "trim_color" in config else "style_trim(_style)"),
             "_tw=style_width(_style)","_cp=style_projection(_style)"]
    groups = {name:[] for name in ("wall","trim","glass","wood","relief","rail","terrace","raw","shutter")}
    paths = {}
    storeys=config.get("storeys")
    if storeys:
        base_z=storeys.get("base_z",0)
        if "heights" in storeys:
            if "ground_height" in storeys or "upper_height" in storeys:
                raise ValueError("Use heights or ground_height and upper_height")
            heights=storeys["heights"]
            if not heights or any(not isinstance(h,(int,float)) or not math.isfinite(h) or h<=0.2 for h in heights):
                raise ValueError("Storey heights must exceed 0.2")
            lines.extend(["_base="+literal(base_z),"_levels="+literal([(i,h) for i,h in enumerate(heights)])])
        else:
            gh,uh=storeys["ground_height"],storeys["upper_height"]
            if min(gh,uh)<=0.2:
                raise ValueError("Storey heights must exceed 0.2")
            lines.extend(["_base="+literal(base_z),"_gh="+literal(gh),"_uh="+literal(uh)])
    else:
        ground=min(p["z"] for p in config["facades"])

    def emit(group,expr):
        groups[group].append(expr)

    def bind(name,expr):
        lines.append(name+"="+expr)
        return name

    def rec(values):
        return "(" + ",".join(values) + ")"

    def array(values):
        return "[" + ",".join(values) + "]"

    catalog={}
    for item in config["facades"]:
        if "id" in item:
            if item["id"] in catalog:
                raise ValueError("Duplicate path id")
            catalog[item["id"]]=item

    def vertex_count(path,seen=()):
        ref=path.get("align_to") or path.get("setback",{}).get("from")
        if ref:
            if ref in seen or ref not in catalog:
                raise ValueError("Invalid or cyclic facade reference")
            return vertex_count(catalog[ref],seen+(ref,))
        return len(path["points"]) if "points" in path else len(path["lengths"])+1

    def path_neighbors(path):
        ref=path.get("align_to") or path.get("setback",{}).get("from")
        return path.get("neighbors",path_neighbors(catalog[ref]) if ref else {})

    def same_front(a,b):
        keys=("points","start","bearing","lengths","corners","setback","align_to")
        return all(a.get(k)==b.get(k) for k in keys)

    def has_incoming_transition(path):
        for other in config["facades"]:
            transition=other.get("transition",{})
            if transition.get("kind","double") not in ("single","double") or not transition:
                continue
            if transition.get("at","top")!="top" or not same_front(path,other):
                continue
            if "level" in path and "level" in other:
                if path["level"]==other["level"]+1:
                    return True
            elif "z" in path and "z" in other:
                if abs(path["z"]-other["z"]-other["height"])<1e-6:
                    return True
        return False

    grids=dict(config.get("axis_grids",{}))
    for name,grid in grids.items():
        if not isinstance(grid.get("bays"),int) or grid["bays"]<1:
            raise ValueError(f"Axis grid {name} requires a positive bay count")
        if "positions" in grid:
            xs = grid["positions"]
            if len(xs) != grid["bays"] or any(b <= a for a, b in zip(xs, xs[1:])):
                raise ValueError(f"Axis grid {name} requires ordered positions.")

    def front_key(path,i):
        if "align_to" in path:
            return front_key(catalog[path["align_to"]],i)
        if "setback" in path:
            spec=path["setback"]
            return ("setback",spec["from"],spec["setback_depth"],i)
        if "points" in path:
            return ("points",tuple(path["points"][i]),tuple(path["points"][i+1]))
        import json
        return ("path",json.dumps([path.get(k) for k in ("start","bearing","lengths","corners")],
                                  sort_keys=True),i)

    front_grids={}
    for path in config["facades"]:
        roof=path.get("roof_terrace")
        if roof:
            if not path.get("classic_cornice"):
                raise ValueError("A roof terrace requires a top cornice")
            if min(roof.get("parapet_height",1.1),roof.get("thickness",0.35),
                   roof.get("deck_thickness",0.24))<=0:
                raise ValueError("Roof terrace dimensions must be positive")
            if "footprint" in roof and len(roof["footprint"])<3:
                raise ValueError("Roof terrace requires a closed footprint")
            thickness=roof.get("thickness",0.35)
            inset=roof.get("deck_inset",thickness-0.05)
            if not math.isfinite(inset) or not 0 < inset <= thickness:
                raise ValueError("Roof deck inset must be positive and within the parapet thickness")
            if "footprint" in roof:
                points=roof["footprint"]
                if any(len(p)!=2 or not all(math.isfinite(v) for v in p) for p in points):
                    raise ValueError("Roof footprint requires finite XY coordinates")
                for i,p in enumerate(points):
                    a,b=points[i-1],points[(i+1)%len(points)]
                    u,v=(p[0]-a[0],p[1]-a[1]),(b[0]-p[0],b[1]-p[1])
                    if u[0]*v[1]-u[1]*v[0]<=1e-8:
                        raise ValueError("Roof footprint must be strictly convex and counterclockwise")
                    lu,lv=math.hypot(*u),math.hypot(*v)
                    n1,n2=(-u[1]/lu,u[0]/lu),(-v[1]/lv,v[0]/lv)
                    bis=(n1[0]+n2[0],n1[1]+n2[1])
                    scale=inset/(bis[0]*n1[0]+bis[1]*n1[1])
                    q=(p[0]+bis[0]*scale,p[1]+bis[1]*scale)
                    for j,start in enumerate(points):
                        end=points[(j+1)%len(points)]
                        cross=(end[0]-start[0])*(q[1]-start[1])-(end[1]-start[1])*(q[0]-start[0])
                        if cross < inset*math.dist(start,end)-1e-6:
                            raise ValueError("Roof deck inset collapses the footprint")
        n=vertex_count(path)-1
        for i in range(n):
            name=path.get("segments",{}).get(str(i),{}).get("axis_grid")
            if name is None:
                continue
            if name not in grids:
                raise ValueError(f"Unknown axis grid: {name}")
            key=front_key(path,i)
            if key in front_grids and front_grids[key]!=name:
                raise ValueError("A facade segment must use one axis grid across storeys")
            front_grids[key]=name

    named_fronts=set(front_grids)
    automatic={}
    for path in config["facades"]:
        n=vertex_count(path)-1
        for i in range(n):
            key=front_key(path,i)
            seg=path.get("segments",{}).get(str(i),{})
            if key in named_fronts or "openings" in seg:
                continue
            count=seg.get("bays",seg.get("composition",{}).get("bays"))
            automatic.setdefault(key,[]).append(count)
    implicit_fronts=set()
    for key,counts in automatic.items():
        declared={n for n in counts if n is not None}
        if len(declared)>1:
            raise ValueError("Automatic storeys on the same facade must share a bay count")
        if len(counts)>1 and declared:
            count=next(iter(declared))
            if count>0:
                name="@auto:"+str(len(implicit_fronts))
                if name in grids:
                    raise ValueError("Reserved axis grid name")
                grids[name]={"bays":count}
                front_grids[key]=name
                implicit_fronts.add(key)

    top_level=max(p["level"] for p in config["facades"]) if storeys else None
    top_z=max(p["z"]+p["height"] for p in config["facades"]) if not storeys else None
    for path in config["facades"]:
        plinth=path.get("plinth")
        if plinth:
            if path.get("level",0)!=0:
                raise ValueError("Plinth is only supported at ground level")
            ph=plinth.get("height",1.0)
            limit=path.get("basement",{}).get("height",float("inf"))
            if not path.get("basement") and "height" in path and ph>=path["height"]:
                raise ValueError("Plinth must be lower than the ground floor")
            if ph<=0 or ph>limit:
                raise ValueError("Plinth height must be positive and fit within the basement")
            if min(plinth.get("panel_width",1.4),plinth.get("projection",0.15),plinth.get("joint",0.018))<=0:
                raise ValueError("Plinth panel dimensions must be positive")
        if path.get("cornice_profile","original") not in ("original","simple"):
            raise ValueError("Unknown cornice profile")
    for pi,path in enumerate(config["facades"]):
        prefix = "_p"+str(pi)
        if storeys:
            if "z" in path or "height" in path:
                raise ValueError("Use level with storeys, or explicit z and height without storeys")
            level=path["level"]
            if not isinstance(level,int) or level<0:
                raise ValueError("Level must be a nonnegative integer")
            if "heights" in storeys:
                if level>=len(heights):
                    raise ValueError("Level is outside the supplied heights")
                Z=f"storey_z_list({level},_base,_levels)"
                H=f"storey_h_list({level},_levels)"
                h=heights[level]
                z=base_z+sum(heights[:level])
            else:
                Z=f"storey_z({level},_base,_gh,_uh)"
                H=f"storey_h({level},_gh,_uh)"
                h=gh if level==0 else uh
                z=base_z+min(1,level)*gh+max(0,level-1)*uh
            ground_level=level==0
        else:
            z,h=path["z"],path["height"]
            if h<=0.2:
                raise ValueError("Facade height must exceed 0.2")
            Z,H=literal(z),literal(h)
            ground_level=path.get("level",0 if z==ground else 1)==0
        if "setback" in path or "align_to" in path:
            ref=path["align_to"] if "align_to" in path else path["setback"]["from"]
            if ref not in paths:
                raise ValueError("Referenced facade must precede the dependent facade")
            if any(k in path for k in ("points","start","lengths","corners")) or ("setback" in path and "align_to" in path):
                raise ValueError("Use one facade path definition")
            source_pts,_,_=paths[ref]
            inherited=path_neighbors(catalog[ref])
            path={**path,"neighbors":path.get("neighbors",inherited)}
            if "align_to" in path:
                pts=source_pts
            else:
                spec=path["setback"]
                if any(c.get("lower")==ref and c.get("upper")==path.get("id") for c in config.get("connections",[])):
                    raise ValueError("Setback already creates the terrace; remove the duplicate connection")
                depth=spec["setback_depth"]
                if depth<=0:
                    raise ValueError("Setback depth must be positive")
                D=bind(prefix+"depth",literal(depth))
                first,second=source_pts[:2]
                lastprev,last=source_pts[-2:]
                prev,nextp=None,None
                if inherited.get("start"):
                    n=inherited["start"]
                    prev=bind(prefix+"offprev",f"advance({first},{literal(n['length'])},bearing({first},{second})+{literal(n['angle'])})")
                if inherited.get("end"):
                    n=inherited["end"]
                    nextp=bind(prefix+"offnext",f"advance({last},{literal(n['length'])},bearing({lastprev},{last})+180-{literal(n['angle'])})")
                pts=[]
                for j,p in enumerate(source_pts):
                    if j==0:
                        expr=f"offset_corner({prev},{p},{second},{D})" if prev else f"offset_endpoint({p},{first},{second},{D})"
                    elif j==len(source_pts)-1:
                        expr=f"offset_corner({lastprev},{p},{nextp},{D})" if nextp else f"offset_endpoint({p},{lastprev},{last},{D})"
                    else:
                        expr=f"offset_corner({source_pts[j-1]},{p},{source_pts[j+1]},{D})"
                    pts.append(bind(prefix+"v"+str(j),expr))
                thick=literal(spec.get("thickness",0.18))
                for a,b,c,d in zip(source_pts,source_pts[1:],pts[1:],pts):
                    emit("terrace",f"deck({a},{b},{c},{d},{Z},{thick})")
                if spec.get("guard",True) and spec.get("parapet","iron")!="none":
                    kind=PAR[spec.get("parapet","iron")]
                    for a,b in zip(source_pts,source_pts[1:]):
                        emit("rail",f"guard_edge({a},{b},{Z},{kind})")
                    if spec.get("side_returns",False):
                        for a,b in ((source_pts[0],pts[0]),(pts[-1],source_pts[-1])):
                            emit("rail",f"guard_edge({a},{b},{Z},{kind})")
        elif "points" in path:
            pts = [bind(prefix+"v"+str(i),literal(tuple(p))) for i,p in enumerate(path["points"])]
        else:
            lengths,corners = path["lengths"],path.get("corners",[])
            if len(corners) != len(lengths)-1:
                raise ValueError("One corner per junction is required")
            pts = [bind(prefix+"v0",literal(tuple(path["start"])))]
            angle = bind(prefix+"a0",literal(path.get("bearing",0)))
            for i,length in enumerate(lengths):
                if length <= 0:
                    raise ValueError("Length must be positive")
                pts.append(bind(prefix+"v"+str(i+1),f"advance({pts[-1]},{literal(length)},{angle})"))
                if i < len(corners):
                    c = corners[i]
                    if not 0 < c["angle"] <= 180 or c.get("turn","left") not in ("left","right"):
                        raise ValueError("Invalid corner")
                    sign = 1 if c.get("turn","left") == "left" else -1
                    angle = bind(prefix+"a"+str(i+1),f"{angle}+(180-{literal(c['angle'])})*{sign}")
        if len(pts)<2:
            raise ValueError("At least two points required")
        if "id" in path:
            if path["id"] in paths:
                raise ValueError("Duplicate path id")
            paths[path["id"]] = (pts,Z,H)
        structural_H=H
        roof_H=structural_H
        transition=path.get("transition")
        cornice_at_top=path.get("classic_cornice",False) and (
            transition is None or transition.get("at","top")=="base")
        is_top=(path["level"]==top_level if storeys else abs(z+h-top_z)<1e-6)
        if cornice_at_top and is_top and not path.get("roof_terrace"):
            # One roof elevation for all segments, even with different window layouts.
            for si in range(len(pts)-1):
                top_segment=path.get("segments",{}).get(str(si),{})
                if path.get("cornice_profile","original" if style=="roman-umbertine" else "simple")=="original":
                    for opening in top_segment.get("openings",[]):
                        sill=literal(opening.get("sill",0.65))
                        height=literal(opening["height"])
                        roof_H=f"roof_opening_height({roof_H},{sill},{height})"
                layout_top=top_segment.get("composition",{})
                if layout_top.get("vertical_layout","legacy")!="historic":
                    continue
                lv=literal(path.get("level",0))
                sl=literal(layout_top.get("sill",-1))
                hd=literal(layout_top.get("headroom",-1))
                dc=DECOR[layout_top.get("decoration","none")]
                roof_H=f"max({roof_H},historic_roof_height({lv},{structural_H},{sl},{hd},{dc}))"
            if roof_H!=structural_H:
                roof_H=bind(prefix+"roofh",roof_H)
        roof=path.get("roof_terrace") if is_top else None
        parapet=literal(roof.get("parapet_height",1.1)) if roof else "0"
        cornice_H=f"({roof_H}+{parapet})" if roof else roof_H
        if roof and "footprint" in roof:
            points=[tuple(p) for p in roof["footprint"]]
            corners=[(points[i-1],p,points[(i+1)%len(points)]) for i,p in enumerate(points)]
            polygon=literal(corners)
            depth=literal(roof.get("deck_thickness",0.24))
            inset=literal(roof.get("deck_inset",roof.get("thickness",0.35)-0.05))
            color=literal(tuple(roof.get("deck_color",(0.22,0.29,0.30))))
            emit("terrace",f"roof_terrace_deck({polygon},{inset},({Z}+{roof_H}-{depth}),{depth}) | mat(color={color})")
        def rounded_spec(pth):
            if "rounded_corners" in pth:
                return pth["rounded_corners"]
            ref=pth.get("align_to")
            return rounded_spec(catalog[ref]) if ref else {}
        rounded=rounded_spec(path)
        corner_data={}
        def numeric_path(pth):
            if "points" in pth:
                return pth["points"]
            if "align_to" in pth:
                return numeric_path(catalog[pth["align_to"]])
            return None
        coords=numeric_path(path)
        trims={}
        for idx,radius in rounded.items():
            j=int(idx)
            if j<=0 or j>=len(pts)-1 or radius<=thickness:
                raise ValueError("Rounded corner needs an internal vertex and radius greater than wall thickness")
            if coords:
                na,nb,nc=coords[j-1:j+2]
                u=(nb[0]-na[0],nb[1]-na[1])
                v=(nc[0]-nb[0],nc[1]-nb[1])
                turn=math.atan2(u[0]*v[1]-u[1]*v[0],u[0]*v[0]+u[1]*v[1])
                if not 0<turn<math.pi:
                    raise ValueError("Rounded corners require a convex left turn")
                trims[j]=radius*math.tan(turn/2)
            aa,bb,cc=pts[j-1:j+2]
            rr=literal(radius)
            center=bind(prefix+"center"+str(j),f"corner_center({aa},{bb},{cc},{rr})")
            angle=bind(prefix+"bearing"+str(j),f"bearing({aa},{bb})-90")
            sweep=bind(prefix+"sweep"+str(j),f"deg(corner_turn({aa},{bb},{cc}))")
            corner_data[j]=(center,angle,sweep,rr)
            bind(prefix+"cs"+str(j),f"corner_start({aa},{bb},{cc},{rr})")
            bind(prefix+"ce"+str(j),f"corner_end({aa},{bb},{cc},{rr})")
        if coords:
            for j in range(len(coords)-1):
                if trims.get(j,0)+trims.get(j+1,0)>=math.dist(coords[j],coords[j+1]):
                    raise ValueError("Rounded corners exceed the available segment length")
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            H=roof_H
            round_start=i in corner_data
            round_end=i+1 in corner_data
            if round_start:
                a=prefix+"ce"+str(i)
            if round_end:
                b=prefix+"cs"+str(i+1)
            p = pts[i-1] if i else a
            n = pts[i+2] if i+2<len(pts) else b
            neighbors = path.get("neighbors",{})
            start,end = neighbors.get("start"),neighbors.get("end")
            def neighbor_point(spec,at_start):
                angle,length = spec["angle"],spec["length"]
                if not 0 < angle < 180 or length <= 0:
                    raise ValueError("Invalid neighbor")
                if at_start:
                    return f"advance({a},{literal(length)},bearing({a},{b})+{literal(angle)})"
                return f"advance({b},{literal(length)},bearing({a},{b})+180-{literal(angle)})"
            if i==0 and start:
                p=bind(prefix+"prev",neighbor_point(start,True))
            if i==len(pts)-2 and end:
                n=bind(prefix+"next",neighbor_point(end,False))
            L=bind(prefix+"l"+str(i),f"dist({a},{b})")
            ms=bind(prefix+"ms"+str(i),f"shift({p},{a},{b})" if (i or start) and not round_start else "0")
            me=bind(prefix+"me"+str(i),f"end_shift({a},{b},{n})" if (i<len(pts)-2 or end) and not round_end else "0")
            if roof:
                depth=literal(roof.get("thickness",0.35))
                emit("wall",f"place(strip(0,{L},0,{depth},({Z}+{roof_H}),{parapet},{L},{ms},{me}),{a},{b})")
            seg=path.get("segments",{}).get(str(i),{})
            key=front_key(path,i)
            op=seg.get("openings")
            grid_name=front_grids.get(key) if key not in implicit_fronts or op is None else None
            grid_count=grids[grid_name]["bays"] if grid_name else None
            grid_spec = grids[grid_name] if grid_name else {}
            axis_list = None
            if "positions" in grid_spec:
                axis_list = bind(prefix+"axes"+str(i), literal(list(enumerate(grid_spec["positions"]))))
            def axis_at(j):
                return (f"axis_position({axis_list},{j})" if axis_list
                        else f"axis_center({L},{grid_count},{j})")
            def fit_layout(expr):
                if axis_list:
                    expr = f"recenter_opening({expr},{axis_at('j')})"
                if "width_limits" in grid_spec:
                    caps = literal(list(enumerate(grid_spec["width_limits"])))
                    expr = f"fit_opening({expr},axis_position({caps},j),{literal(grid_spec.get('min_width', 0))})"
                return expr
            layout=seg.get("composition")
            if grid_count is not None:
                requested=seg.get("bays",layout.get("bays") if layout is not None else None)
                if requested is not None and requested!=grid_count:
                    raise ValueError("Bay count differs from the shared axis grid")
                if layout is not None:
                    layout={**layout,"bays":grid_count}
                elif op is None:
                    layout={"bays":grid_count}
                if op is not None:
                    axes=[o.get("axis") for o in op]
                    if any(not isinstance(j,int) or not 0<=j<grid_count for j in axes):
                        raise ValueError("Openings on a shared grid require a valid zero-based axis")
                    if len(set(axes))!=len(axes):
                        raise ValueError("Two openings cannot occupy the same axis")

            if seg.get("composition") is not None and (op is not None or "bays" in seg):
                raise ValueError("Composition cannot be combined with openings or bays")
            # A bay count uses the same Sculta composition rules by default.
            if layout is None and op is None and seg.get("bays",1)>0:
                layout={"bays":seg["bays"]} if "bays" in seg else {}
            if layout is not None:
                if "bays" in layout and (not isinstance(layout["bays"],int) or layout["bays"]<1):
                    raise ValueError("Composition bays must be a positive integer")
                def override(key):
                    return literal(layout.get(key,-1))
                count=bind(prefix+"count"+str(i),f"layout_count({L},_style,{override('bays')},{override('spacing')})")
                profile=layout.get("opening_profile","roman-umbertine" if style=="roman-umbertine" and "level" in path else "free")
                if profile not in ("free","roman-umbertine"):
                    raise ValueError("Unknown opening profile")
                shape=SHAPES[layout.get("shape","rectangular")]
                decor=DECOR[layout.get("decoration","none")]
                # Leave room for the frame, crown, slab and plaster.
                head=literal(max(layout.get("headroom", 0.75),
                                 0.70 + layout.get("pediment_rise", 0.42) if decor else 0.75,
                                 (2.10 if decor else 1.90) if cornice_at_top and is_top and not path.get("roof_terrace") else 0))
                vertical=layout.get("vertical_layout","legacy")
                if vertical not in ("legacy","historic"):
                    raise ValueError("Unknown vertical layout")
                if vertical=="historic" and profile!="roman-umbertine":
                    raise ValueError("Historic vertical layout requires the Roman Umbertine opening profile")
                if layout.get("band_style","single") not in ("single","double","none"):
                    raise ValueError("Unknown band style")
                if vertical=="historic":
                    level=literal(path.get("level",0))
                    roof_head=literal(max(float(head), layout.get("headroom", 1.90 + 0.20*bool(decor)))) if cornice_at_top and not path.get("roof_terrace") else head
                    args=f"{L},{H},{count},{level},{override('sill')},{roof_head},{shape},{decor},{override('pediment_rise')}"
                    opener="historic_open_cornice" if cornice_at_top and not path.get("roof_terrace") else "historic_open"
                    if path.get("roof_terrace"):
                        args=f"{L},{H},{count},{level},{override('sill')},{override('headroom')},{shape},{decor},{override('pediment_rise')}"
                    layout_expr=f"[{fit_layout(f'{opener}({args},j)')} for j in range({count})]"
                elif profile=="roman-umbertine":
                    level=literal(path.get("level",0))
                    args=f"{L},{H},{count},_style,{level},{override('sill')},{override('band_offset')},{shape},{decor},{override('pediment_rise')},{head}"
                    layout_expr=f"[{fit_layout(f'profile_open({args},j)')} for j in range({count})]"
                else:
                    args=f"{L},{H},{count},_style,{override('width_ratio')},{override('sill')},{head},{override('band_offset')},{shape},{decor},{override('pediment_rise')}"
                    layout_expr=f"[{fit_layout(f'layout_open({args},j)')} for j in range({count})]"
                openings=[]
            elif op is None:
                count=seg.get("bays",1)
                openings=[f"auto_open({L},{H},{count},{j})" for j in range(count)]
            else:
                openings=[]
            explicit=[]
            if op is not None:
                for o in op:
                    if grid_count is None and "center" not in o:
                        raise ValueError("An axis opening requires a shared axis grid")
                    sh=SHAPES[o.get("shape","rectangular")]
                    d=DECOR[o.get("decoration","none")]
                    par=PAR[o.get("parapet","iron")]
                    center=axis_at(o["axis"]) if grid_count is not None else literal(o["center"])
                    values=[center,literal(o["width"]),literal(o["height"]),
                            literal(o.get("sill",0.65)),str(sh),literal(o.get("rise",o["width"]*0.25)),
                            str(int(o.get("kind")=="door")),str(d),literal(o.get("pediment_rise",0.3)),
                            str(int(o.get("keystone",False))),literal(o.get("balcony",0)),str(par)]
                    openings.append(rec(values))
                    explicit.append((o,values))
            original_op=bind(prefix+"opraw"+str(i),layout_expr if layout is not None else array(openings))
            street_entry=ground_level and bool(path.get("basement"))
            entrance_fit=ground_level and any(o.get("kind")=="door" for o in (op or []))
            if entrance_fit:
                transition=path.get("transition")
                if transition is not None:
                    depth={"double":0.22,"single":0.12,"none":0}.get(transition.get("kind","double"),0)
                    if transition.get("at","top")=="base" and path.get("classic_cornice",False):
                        depth=0.42
                    elif transition.get("at","top")=="base":
                        depth=0
                else:
                    depth=0.42 if path.get("classic_cornice",False) else 0.12
                original_op=bind(prefix+"entryfit"+str(i),f"entrance_clearance({original_op},{H},_tw,{literal(depth)})")
            OP=bind(prefix+"op"+str(i),f"street_ops({original_op})" if ground_level else original_op)
            emit("wall",f"place(wall_part({L},{ms},{me},{Z},{H},_th,{OP}),{a},{b})")
            def composition_band():
                if vertical=="historic":
                    double=int(layout.get("band_style","single")=="double")
                    return f"historic_band({L},{ms},{me},{Z},{H},{level},{override('sill')},{override('band_offset')},_cp,{double})"
                if profile=="roman-umbertine":
                    return f"profile_layout_band({L},{ms},{me},{Z},{H},_style,{level},{override('sill')},{override('band_offset')},_cp)"
                return f"layout_band({L},{ms},{me},{Z},{H},_style,{override('band_offset')},_cp)"
            def classic_band():
                if path.get("cornice_profile","original" if style=="roman-umbertine" else "simple")=="simple":
                    return f"classic_cornice({L},{ms},{me},{Z},{cornice_H},_cp)"
                projection=literal(path.get("cornice_projection",0.68))
                brackets=int(path.get("cornice_brackets",True))
                return f"original_cornice({L},{ms},{me},{Z},{cornice_H},{projection},{brackets})"
            bands=[]
            default_band=not has_incoming_transition(path)
            if layout is not None and layout.get("band_style")=="none":
                default_band=False
            def band_enabled():
                return layout.get("band",default_band) and layout.get("band_style","single")!="none"
            transition=path.get("transition")
            if transition is not None:
                if layout is not None and band_enabled():
                    bands.append(composition_band())
                kind=transition.get("kind","double")
                at={"base":0,"top":1}[transition.get("at","top")]
                projection=literal(transition["projection"]) if "projection" in transition else "_cp"
                if kind=="double":
                    gap=literal(transition.get("gap",0.22))
                    bands.append(f"transition_double({L},{ms},{me},{Z},{H},{at},{projection},{gap})")
                elif kind=="single":
                    bands.append(f"transition_single({L},{ms},{me},{Z},{H},{at},{projection})")
                elif kind!="none":
                    raise ValueError("Unknown transition kind")
                if path.get("classic_cornice",False) and at==0:
                    bands.append(classic_band())
            elif layout is None:
                bands.append(classic_band() if path.get("classic_cornice",False) else f"cornice({L},{ms},{me},{Z},{H},_cp)")
            else:
                if band_enabled():
                    bands.append(composition_band())
                if path.get("classic_cornice",False):
                    bands.append(classic_band())
            frame_op=OP
            frame_z=Z
            if street_entry:
                bh=literal(path["basement"]["height"])
                frame_op=f"entry_frames({OP},{bh})"
                frame_z=f"({Z}-{bh})"
            if bands or layout is not None or op:
                emit("trim",f"place(add({array(bands)}+frames({frame_op},_th,{frame_z},_tw)),{a},{b})")
            pilasters=seg.get("pilasters",[])
            if pilasters:
                width=literal(seg.get("pilaster_width",0.34))
                positions=literal(pilasters)
                emit("trim",f"add([place(pilaster(x,{Z},{H},{width}),{a},{b}) for x in {positions}])")
            # Select semantic records for each material. Geometry remains in Sculta.
            def subset(label,records):
                expr=array(records)
                if entrance_fit:
                    expr=f"entrance_clearance({expr},{H},_tw,{literal(depth)})"
                return bind(prefix+label+str(i),expr)
            windows = openings if "openings" not in seg else [rec(v) for o,v in explicit if o.get("kind")!="door"]
            doors = [rec(v) for o,v in explicit if o.get("kind")=="door"]
            decorated = [rec(v) for o,v in explicit if o.get("decoration","none")!="none" or o.get("keystone")]
            balconies = [rec(v) for o,v in explicit if o.get("balcony",0)>0]
            for group,records in (("glass",windows),("wood",doors),("trim",decorated),("rail",balconies)):
                if not records:
                    continue
                subset_name=subset(group,records)
                entry_depth=literal(path["basement"]["height"]) if street_entry else "0"
                wood_fn=f"street_door_pane(c,w,h,s,sh,r,_th,{Z},{entry_depth})" if ground_level else f"window_pane(c,w,h,s,sh,r,_th,{Z})"
                fn={"glass":f"window_pane(c,w,h,s,sh,r,_th,{Z})",
                    "wood":wood_fn,
                    "trim":f"decoration(c,w,h,s,sh,r,k,d,pr,key,bal,par,{Z},_tw)",
                    "rail":f"balcony_slab(c,w,s,{Z},bal)"}[group]
                emit("trim" if group=="rail" else group,f"add([place({fn},{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {subset_name}])")
                if group=="rail":
                    for guard_group,parapets in (("rail",{"iron"}),("trim",{"stone_balustrade","solid_masonry"})):
                        guards=[rec(v) for o,v in explicit if o.get("balcony",0)>0 and o.get("parapet","iron") in parapets]
                        if guards:
                            guard_name=subset("guards_"+guard_group,guards)
                            emit(guard_group,f"add([place(balcony_guard(c,w,s,{Z},bal,par),{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {guard_name}])")

            support_records=[rec(v) for o,v in explicit if o.get("balcony",0)>0 and o.get("balcony_supports",False)]
            if support_records:
                sup=subset("supports",support_records)
                emit("trim",f"add([place(balcony_supports(c,w,s,{Z},bal),{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {sup}])")
            if layout is not None:
                emit("glass",f"add([place(window_pane(c,w,h,s,sh,r,_th,{Z}),{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {OP}])")
            if layout is not None and layout.get("decoration","none")!="none":
                emit("trim",f"add([place(decoration(c,w,h,s,sh,r,k,d,pr,key,bal,par,{Z},_tw),{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {OP}])")
            def shutter_fn():
                return f"shutter_variation(c,w,h,s,{Z},{literal(seed)}+{pi*31+i*101})" if seed is not None else f"shutters(c,w,h,s,{Z})"
            if layout is not None and layout.get("shutters",False):
                emit("shutter",f"add([place({shutter_fn()},{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {OP}])")
            shutter_records=[rec(v) for o,v in explicit if o.get("shutters",False) and "shutter_angles" not in o and o.get("kind")!="door"]
            if shutter_records:
                sr=subset("shutters",shutter_records)
                emit("shutter",f"add([place({shutter_fn()},{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {sr}])")
            for o,v in explicit:
                if "shutter_angles" not in o or o.get("kind")=="door":
                    continue
                angles=o["shutter_angles"]
                if len(angles)!=2 or any(not isinstance(x,(int,float)) or not 0<=x<=180 for x in angles):
                    raise ValueError("Shutter angles must be two values from 0 to 180")
                c,w,wh,s=v[:4]
                emit("shutter",f"place(hinged_shutter({c},{w},{wh},{s},{Z},{literal(angles[0])},{literal(angles[1])}),{a},{b})")
            arch_records=[rec(v) for o,v in explicit if o.get("arch_stones",False)]
            if arch_records:
                ar=subset("archstones",arch_records)
                emit("trim",f"add([place(arch_stones(c,w,h,s,{Z}),{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {ar}])")
            plinth=path.get("plinth") if ground_level else None
            RZ,RH=Z,H
            if plinth and not path.get("basement"):
                ph=literal(plinth.get("height",1.0))
                RZ,RH=f"({Z}+{ph})",f"max(0.001,{H}-{ph})"
            for zone in seg.get("rustication",[]):
                widths=zone.get("block_widths",[1.45,0.75])
                if not widths or min(widths)<=0:
                    raise ValueError("Block widths must be positive")
                pairs=[(w,widths[:j]) for j,w in enumerate(widths)]
                period=bind(prefix+"period"+str(i)+"_"+str(len(groups["relief"])),f"sum({literal(widths)})")
                tone=literal(zone.get("tone",0.85))
                l=literal(zone.get("start",0))
                r=literal(zone["end"]) if "end" in zone else L
                args=f"{l},{r},{RZ},{RH},{literal(zone.get('course_height',0.42))},{literal(pairs)},{period},{literal(zone.get('projection',0.09))},{literal(zone.get('joint',0.025))},{L},{ms},{me},{OP},{Z},_tw"
                q=path.get("corner_quoins")
                if q and (i>0 or q.get("ends",True) or i<len(pts)-2):
                    qs=int((i>0 or q.get("ends",True)) and not round_start)
                    qe=int((i<len(pts)-2 or q.get("ends",True)) and not round_end)
                    args+=f",{qs},{qe},{literal(q.get('long',0.95))},{literal(q.get('short',0.55))}"
                    module="rust_quoin_zone"
                else:
                    module="rust_zone"
                if zone.get("profile","flat")=="bossed":
                    module="bossed_quoin_zone" if module=="rust_quoin_zone" else "bossed_zone"
                elif zone.get("profile","flat")!="flat":
                    raise ValueError("Unknown rustication profile")
                color=literal(tuple(zone["color"])) if "color" in zone else f"tint(_wc,{tone})"
                emit("relief",f"place({module}({args}),{a},{b}) | mat(color={color})")
            for detail in seg.get("details",[]):
                kind=detail["kind"]
                dz=f"({Z}+{literal(detail.get('z',0))})"
                x=literal(detail.get("x",0))
                w=literal(detail.get("width",0.5))
                dh=literal(detail.get("height",1))
                dp=literal(detail.get("projection",0.14))
                if kind=="pilaster":
                    variant={"plain":(0,0),"fluted":(1,0),"ornate":(1,1)}[detail.get("variant","fluted")]
                    expr=f"order_pilaster({x},{dz},{dh},{w},{dp},{variant[0]},{variant[1]})"
                elif kind=="frieze":
                    l=literal(detail["start"])
                    r=literal(detail["end"])
                    variant={"plain":0,"rosettes":1,"diamonds":2}[detail.get("variant","rosettes")]
                    expr=f"carved_frieze({L},{ms},{me},{l},{r},{dz},{dh},{dp},{variant},{literal(detail.get('spacing',0.55))})"
                elif kind=="crown":
                    variant={"lintel":0,"triangular":1,"curved":2,"ornate":3}[detail.get("variant","triangular")]
                    expr=f"window_crown({x},{dz},{w},{dh},{variant})"
                elif kind=="arch_ring":
                    expr=f"radial_surround({x},{w},{dh},0,{dz})"
                else:
                    raise ValueError("Unknown facade detail")
                color=literal(tuple(detail["color"])) if "color" in detail else "_tc"
                emit("trim",f"place({expr},{a},{b}) | mat(color={color})")
            for band in seg.get("vertical_bands",[]):
                l,r=literal(band["start"]),literal(band["end"])
                args=f"{L},{ms},{me},{Z},{l},{r},{Z},{H},{literal(band.get('course_height',0.42))},{literal(band.get('projection',0.09))},{literal(band.get('joint',0.025))},{OP},_tw"
                color=literal(tuple(band["color"])) if "color" in band else f"tint(_wc,{literal(band.get('tone',0.85))})"
                emit("relief",f"place(relief_cut(vertical_band({args}),{OP},{Z},_tw),{a},{b}) | mat(color={color})")
            q=path.get("corner_quoins")
            if q:
                qs=int((i>0 or q.get("ends",True)) and not round_start)
                qe=int((i<len(pts)-2 or q.get("ends",True)) and not round_end)
                if qs or qe:
                    args=f"{L},{ms},{me},{RZ},{RH},{literal(q.get('course_height',0.42))},{literal(q.get('long',0.95))},{literal(q.get('short',0.55))},{literal(q.get('projection',0.09))},{literal(q.get('joint',0.025))},{qs},{qe},{OP},_tw"
                    qcolor=literal(tuple(q["color"])) if "color" in q else f"tint(_wc,{literal(q.get('tone',0.85))})"
                    emit("relief",f"place(quoins({args}),{a},{b}) | mat(color={qcolor})")
            base=path.get("basement")
            if base:
                bh=literal(base["height"])
                count=base.get("bays",max(1,round(3)))
                BZ=f"({Z}-{bh})"
                base_profile=base.get("opening_profile","roman-umbertine" if style=="roman-umbertine" else "free")
                if base_profile not in ("free","roman-umbertine"):
                    raise ValueError("Unknown basement opening profile")
                base_module="basement_profile_ops" if base_profile=="roman-umbertine" else "basement_ops"
                if grid_count is not None and "bays" in base and base["bays"]!=grid_count:
                    raise ValueError("Basement bay count differs from the shared axis grid")
                if grid_count is not None or (street_entry and doors):
                    door_set=bind(prefix+"entries"+str(i),array(doors) if street_entry else "[]")
                    margin=f"basement_margin({ms},{me},_th)"
                    if grid_count is not None:
                        count=grid_count
                        profile_flag=int(base_profile=="roman-umbertine")
                        terms=[]
                        for j in range(count):
                            opening=f"axis_basement_open({L},{count},{j},{bh},{profile_flag})"
                            if axis_list:
                                opening=f"recenter_opening({opening},{axis_at(j)})"
                            if "width_limits" in grid_spec:
                                caps=literal(list(enumerate(grid_spec["width_limits"])))
                                opening=f"fit_opening({opening},axis_position({caps},{j}),0)"
                            terms.append(f"[{opening} for q in range(base_clear({axis_at(j)},1.25,{door_set}))]")
                    else:
                        candidate="basement_profile_open" if base_profile=="roman-umbertine" else "basement_open"
                        terms=[f"[{candidate}({L},{bh},{count},{j},{margin}) for q in range(base_clear(base_center({L},{count},{j},{margin}),1.25,{door_set}))]" for j in range(count)]
                    bwin=bind(prefix+"basewins"+str(i),"+".join(terms) if terms else "[]")
                    bop=bind(prefix+"baseops"+str(i),f"{bwin}+entry_below({door_set},{bh})")
                    grilles=f"[place(grille(c,w,h,s,{BZ},_th),{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {bwin}]" if base.get("grilles",True) else "[]"
                    if street_entry and doors:
                        handles=f"[place(entry_handle(c,{BZ},_th),{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {door_set}]"
                        emit("rail",f"add({grilles}+{handles})")
                    elif base.get("grilles",True):
                        # The unoccupied grid contains one opening per axis.
                        emit("rail",f"add({grilles})")
                else:
                    bop=f"{base_module}({L},{bh},{count},{ms},{me},_th)"
                    if base.get("grilles",True) and count>0:
                        grille_module="basement_profile_grilles" if base_profile=="roman-umbertine" else "basement_grilles"
                        emit("rail",f"place({grille_module}({L},{bh},{count},{ms},{me},_th,{BZ}),{a},{b})")
                # Basement openings have their own dark glazing, behind the grille.
                pane_ops=bwin if grid_count is not None or (street_entry and doors) else bop
                emit("glass",f"add([place(basement_pane(c,w,h,s,sh,r,_th,{BZ}),{a},{b}) for (c,w,h,s,sh,r,k,d,pr,key,bal,par) in {pane_ops}]) | mat(color=basement_color(),roughness=0.85)")
                emit("wall",f"place(wall_part({L},{ms},{me},{BZ},{bh},_th,{bop}),{a},{b})")
                BRZ,BRH=BZ,bh
                has_base_relief=not plinth or plinth.get("height",1.0)<base["height"]-1e-6
                if plinth:
                    ph=literal(plinth.get("height",1.0))
                    BRZ,BRH=f"({BZ}+{ph})",f"({bh}-{ph})"
                zones=seg.get("rustication",[]) if ground_level else []
                q=path.get("corner_quoins") if ground_level else None
                if zones and has_base_relief:
                    for zi,zone in enumerate(zones):
                        widths=zone.get("block_widths",[1.45,0.75])
                        pairs=[(w,widths[:j]) for j,w in enumerate(widths)]
                        period=bind(prefix+"baseperiod"+str(i)+"_"+str(zi),f"sum({literal(widths)})")
                        l=literal(zone.get("start",0))
                        r=literal(zone["end"]) if "end" in zone else L
                        args=f"{l},{r},{BRZ},{BRH},{literal(zone.get('course_height',0.42))},{literal(pairs)},{period},{literal(zone.get('projection',0.09))},{literal(zone.get('joint',0.025))},{L},{ms},{me},{bop},{BZ},_tw"
                        color=literal(tuple(zone["color"])) if "color" in zone else f"tint(_wc,{literal(zone.get('tone',0.85))})"
                        module="rust_zone"
                        if q:
                            qs=int((i>0 or q.get("ends",True)) and not round_start)
                            qe=int((i<len(pts)-2 or q.get("ends",True)) and not round_end)
                            args+=f",{qs},{qe},{literal(q.get('long',0.95))},{literal(q.get('short',0.55))}"
                            module="rust_quoin_zone"
                        emit("relief",f"place({module}({args}),{a},{b}) | mat(color={color})")
                elif has_base_relief:
                    emit("relief",f"place(rust_zone(0,{L},{BRZ},{BRH},0.35,[(1.4,[])],1.4,0.05,0.012,{L},{ms},{me},{bop},{BZ},_tw),{a},{b}) | mat(color=tint(_tc,0.86))")
                if q and has_base_relief:
                    qs=int((i>0 or q.get("ends",True)) and not round_start)
                    qe=int((i<len(pts)-2 or q.get("ends",True)) and not round_end)
                    if qs or qe:
                        args=f"{L},{ms},{me},{BRZ},{BRH},{literal(q.get('course_height',0.42))},{literal(q.get('long',0.95))},{literal(q.get('short',0.55))},{literal(q.get('projection',0.09))},{literal(q.get('joint',0.025))},{qs},{qe},{bop},_tw"
                        qcolor=literal(tuple(q["color"])) if "color" in q else f"tint(_wc,{literal(q.get('tone',0.85))})"
                        emit("relief",f"place(quoins({args}),{a},{b}) | mat(color={qcolor})")
            if plinth:
                ph=literal(plinth.get("height",1.0))
                if base:
                    pz=BZ
                    pop=f"({bop}+shift_openings({OP},{bh}))"
                else:
                    pz=Z
                    pop=OP
                color=literal(tuple(plinth.get("color",[0.78,0.70,0.55])))
                args=f"{L},{ms},{me},{pz},{ph},{literal(plinth.get('panel_width',1.4))},{literal(plinth.get('projection',0.15))},{literal(plinth.get('joint',0.018))},{pop},_tw"
                emit("relief",f"place(plinth_panels({args}),{a},{b}) | mat(color={color})")
            for endpoint,neighbor in (("start",start if i==0 else None),("end",end if i==len(pts)-2 else None)):
                if not neighbor or neighbor["height"] >= z+h:
                    continue
                # The exposed height and miter are evaluated in Sculta.
                far=p if endpoint=="start" else n
                aa,bb=(far,a) if endpoint=="start" else (b,far)
                NN=literal(neighbor["height"])
                bottom=f"max({Z},{NN})"
                exposed=f"max(0.001,{Z}+{H}-{bottom})"
                rL=f"dist({aa},{bb})"
                rms=f"shift({a},{b},{far})" if endpoint=="end" else "0"
                rme=f"end_shift({aa},{bb},{b})" if endpoint=="start" else "0"
                active=f"positive({Z}+{H}-{bottom})"
                if neighbor.get("finish","raw")=="raw":
                    expr=f"place(wall_part({rL},{rms},{rme},{bottom},{exposed},_th,[]),{aa},{bb})"
                    emit("raw",f"add([{expr} for j in range({active})])")
                else:
                    count=neighbor.get("bays",2)
                    nop=f"basement_ops({rL},{exposed},{count},{rms},{rme},_th)"
                    emit("wall",f"add([place(wall_part({rL},{rms},{rme},{bottom},{exposed},_th,{nop}),{aa},{bb}) for j in range({active})])")
                    emit("trim",f"add([place(add([cornice({rL},{rms},{rme},{bottom},{exposed},_cp)]+frames({nop},_th,{bottom},_tw)),{aa},{bb}) for j in range({active})])")
        # Curved connectors are generated in Sculta between the tangent faces.
        for j,(aa,bb,cc,rr) in corner_data.items():
            ca=f"{aa},{bb},{cc},{rr}"
            emit("wall",f"corner_strip({ca},0,-_th,{Z},{roof_H})")
            if roof:
                depth=literal(roof.get("thickness",0.35))
                emit("wall",f"corner_strip({ca},0,-{depth},({Z}+{roof_H}),{parapet})")
            base=path.get("basement")
            if base:
                bh=literal(base["height"])
                emit("wall",f"corner_strip({ca},0,-_th,({Z}-{bh}),{bh})")
            pl=path.get("plinth") if ground_level else None
            if pl:
                ph=literal(pl.get("height",1.0))
                pz=f"({Z}-{literal(base['height'])})" if base else Z
                color=literal(tuple(pl.get("color",[0.78,0.70,0.55])))
                emit("relief",f"corner_panels({ca},{pz},{ph},{literal(pl.get('projection',0.15))},{literal(pl.get('joint',0.018))},{literal(pl.get('panel_width',1.4))}) | mat(color={color})")
            zones=path.get("segments",{}).get(str(j-1),{}).get("rustication",[])
            for zone in zones:
                if "start" in zone or "end" in zone:
                    continue
                color=literal(tuple(zone["color"])) if "color" in zone else f"tint(_wc,{literal(zone.get('tone',0.85))})"
                emit("relief",f"corner_courses({ca},{Z},{roof_H},{literal(zone.get('course_height',0.42))},{literal(zone.get('projection',0.09))},{literal(zone.get('joint',0.025))}) | mat(color={color})")
            left=path.get("segments",{}).get(str(j-1),{})
            lay=left.get("composition")
            if lay is not None and lay.get("band",not has_incoming_transition(path)) and lay.get("band_style","single")!="none":
                double=int(lay.get("band_style","single")=="double")
                lv=literal(path.get("level",0))
                sl=literal(lay.get("sill",-1))
                off=literal(lay.get("band_offset",-1))
                if lay.get("vertical_layout","legacy")=="historic":
                    emit("trim",f"corner_historic_band({ca},{Z},{roof_H},{lv},{sl},{off},_cp,{double})")
                elif lay.get("opening_profile","roman-umbertine" if style=="roman-umbertine" and "level" in path else "free")=="roman-umbertine":
                    bz=f"profile_band_z({lv},_style,{roof_H},{sl},{off})"
                    emit("trim",f"add([corner_band({ca},({Z}+{bz}-0.16),0.08,_cp*0.55),corner_band({ca},({Z}+{bz}-0.08),0.08,_cp)])")
                else:
                    bz=f"layout_band_z(_style,{roof_H},{off})"
                    emit("trim",f"add([corner_band({ca},({Z}+{bz}-0.16),0.08,_cp*0.55),corner_band({ca},({Z}+{bz}-0.08),0.08,_cp)])")
            tr=path.get("transition")
            if tr and tr.get("kind","double")!="none":
                at=Z if tr.get("at","top")=="base" else f"({Z}+{roof_H})"
                cp=literal(tr["projection"]) if "projection" in tr else "_cp"
                if tr.get("kind","double")=="double":
                    gap=literal(tr.get("gap",0.22))
                    emit("trim",f"add([corner_band({ca},({at}-0.22),0.12,{cp}*0.72),corner_band({ca},({at}+{gap}-0.10),0.10,{cp})])")
                else:
                    emit("trim",f"corner_band({ca},({at}-0.12),0.12,{cp})")
            if not tr and lay is None and not path.get("classic_cornice",False):
                emit("trim",f"corner_band({ca},({Z}+{roof_H}-0.12),0.12,_cp)")
            if cornice_at_top:
                original=path.get("cornice_profile","original" if style=="roman-umbertine" else "simple")=="original"
                if original:
                    emit("trim",f"corner_cornice({ca},{Z},{cornice_H},{literal(path.get('cornice_projection',0.68))},{int(path.get('cornice_brackets',True))})")
                else:
                    emit("trim",f"corner_classic({ca},{Z},{cornice_H},_cp)")
        for terrace in path.get("terraces",[]):
            i=terrace["segment"]
            a,b=pts[i:i+2]
            l,r,d=(literal(terrace[k]) for k in ("start","end","depth"))
            L=f"{prefix}l{i}"
            ms=f"{prefix}ms{i}"
            me=f"{prefix}me{i}"
            emit("terrace",f"place(terrace_join_slab({l},{r},{d},{Z},{literal(terrace.get('thickness',0.18))},{L},{ms},{me}),{a},{b})")
            if terrace.get("guard",True) and terrace.get("parapet","iron")!="none":
                kind=PAR[terrace.get("parapet","iron")]
                sides=terrace.get("side_returns")
                if sides is None:
                    # A terrace ends at its own boundaries, usually inside the
                    # facade. Only suppress a return at a connected corner.
                    gs=int(terrace["start"] > 1e-6 or
                           not (i == 0 and path.get("neighbors", {}).get("start")))
                    ge=int(i < len(pts)-2 or not path.get("neighbors", {}).get("end")
                           or terrace["end"] < math.dist(path["points"][i], path["points"][i+1])-1e-6
                           ) if "points" in path else 1
                else:
                    gs=ge=int(sides)
                emit("rail",f"place(terrace_join_guard({l},{r},{d},{Z},{kind},{L},{ms},{me},{gs},{ge}),{a},{b})")
    for con in config.get("connections",[]):
        low,_,_=paths[con["lower"]]
        up,uz,_=paths[con["upper"]]
        if len(low)!=len(up):
            raise ValueError("Connected paths need corresponding vertices")
        for a,b,c,d in zip(low,low[1:],up[1:],up):
            emit("terrace",f"deck({a},{b},{c},{d},{uz},{literal(con.get('thickness',0.18))})")
    colors={"wall":"_wc","trim":"_tc","glass":"(0.16,0.27,0.36)","wood":"(0.23,0.13,0.083)",
            "relief":"tint(_wc,0.85)","rail":"(0.19,0.20,0.21)","terrace":"_tc","raw":"(0.52,0.52,0.51)","shutter":"(0.10,0.13,0.12)"}
    header="\n".join(lines)+"\n"
    parts={}
    for name,items in groups.items():
        for index,item in enumerate(items):
            material="" if "| mat(" in item else f" | mat(color={colors[name]})"
            parts[f"{name}_{index}"]=header+f"{name}={item}{material}\n"
    return parts
