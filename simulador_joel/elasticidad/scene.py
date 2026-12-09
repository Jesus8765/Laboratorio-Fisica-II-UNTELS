"""Geometría y estados en Python; HTML/CSS/JS presentan el laboratorio."""
import json
from math import cos, sin, pi, sqrt
from pathlib import Path
import plotly.graph_objects as go
from .formatting import format_strain


def box(x0,x1,y0,y1,z0,z1,color,name):
    return go.Mesh3d(x=[x0,x1,x1,x0,x0,x1,x1,x0],y=[y0,y0,y1,y1,y0,y0,y1,y1],
        z=[z0,z0,z0,z0,z1,z1,z1,z1],i=[0,0,4,4,0,0,1,1,2,2,3,3],
        j=[1,2,5,6,1,5,2,6,3,7,0,4],k=[2,3,6,7,5,4,6,5,7,6,4,7],
        color=color,name=name,flatshading=True,hoverinfo="name",showscale=False,
        lighting=dict(ambient=0.45,diffuse=0.8,specular=0.8,roughness=0.25),lightposition=dict(x=100,y=-150,z=250))


def cylinder(x,y,z0,z1,radius,color,name):
    n=24
    xx=[x+radius*cos(2*pi*i/n) for i in range(n)]*2+[x,x]
    yy=[y+radius*sin(2*pi*i/n) for i in range(n)]*2+[y,y]
    ii,jj,kk=[],[],[]
    for i in range(n):
        j=(i+1)%n
        ii.extend([i,i,2*n,2*n+1]); jj.extend([j,j+n,j,i+n]); kk.extend([j+n,i+n,i,j+n])
    return go.Mesh3d(x=xx,y=yy,z=[z0]*n+[z1]*n+[z0,z1],i=ii,j=jj,k=kk,color=color,name=name,
        hoverinfo="name",showscale=False,lighting=dict(ambient=0.4,diffuse=0.85,specular=1,roughness=0.18),
        lightposition=dict(x=100,y=-150,z=250))


def machine_figure(result,amplification=1000):
    p,r=result["params"],result["results"]
    delta=2*r["strain"]*amplification
    if amplification<=0 or delta>1.5:
        raise ValueError("Amplificación fuera del intervalo visual permitido.")
    radius=min(0.25,max(0.045,0.11*sqrt(p["area_m2"]/1e-4)))
    metal={"steel":"#adb7b1","aluminum":"#d5dad4","copper":"#b97e50"}.get(p["material_id"],"#819b84")
    static=[box(-2.4,2.6,-1.4,1.4,-0.12,-0.03,"#d9d7c9","Mesa de laboratorio"),
        box(-1.55,1.55,-0.8,0.8,0,0.27,"#556c60","Bancada de la máquina"),
        box(-1.42,1.42,-0.68,0.68,0.27,0.4,"#a2afa4","Placa de acero"),
        box(-1.5,1.5,-0.52,0.52,5,5.35,"#556c60","Travesaño superior"),
        cylinder(0,0,4.6,5.02,0.24,"#9baebb","Actuador axial"),
        box(-0.35,0.35,-0.29,0.29,0.4,0.68,"#738ca4","Mordaza inferior fija"),
        box(-0.22,0.22,-0.32,-0.29,0.46,0.63,"#263c4d","Cara de sujeción inferior"),
        box(1.7,2.45,-0.25,0.35,0.3,1.4,"#8a9788","Consola de control"),
        box(1.77,2.38,-0.28,-0.25,0.87,1.28,"#2d4d41","Pantalla de la consola")]
    for x in [-1.13,1.13]:
        static.extend([cylinder(x,0,0.4,5,0.105,"#cad7df","Columna de guía cromada"),
                       cylinder(x,0,0.4,0.65,0.17,"#8298ad","Anclaje de columna")])
        for i in range(12):
            static.append(cylinder(x,0,0.75+i*0.33,0.78+i*0.33,0.112,"#8096aa","Aro de la columna"))
    for x in [-1.3,1.3]:
        for y in [-0.5,0.5]:
            static.append(cylinder(x,y,0.4,0.44,0.07,"#344a60","Perno de anclaje"))
    static.append(go.Scatter3d(x=[-0.35,-0.35],y=[0.4,0.4],z=[0.68,2.68],mode="lines",
        line=dict(color="#57748f",width=3,dash="dash"),hoverinfo="name",name="Longitud inicial de referencia"))

    def moving(t):
        top=2.68+delta*t
        return [cylinder(0,0,0.68,top,radius,metal,"Probeta circular de sección constante"),
            box(-1.34,1.34,-0.35,0.35,top+0.34,top+0.58,"#718b79","Cabezal móvil"),
            box(-0.35,0.35,-0.29,0.29,top,top+0.33,"#9baebe","Mordaza superior"),
            box(-0.22,0.22,-0.32,-0.29,top+0.06,top+0.25,"#263c4d","Cara de sujeción superior"),
            cylinder(0,0,top+0.58,4.9,0.095,"#e1e8ee","Vástago del actuador"),
            go.Scatter3d(x=[0,0,0.06,0,-0.06],y=[-0.4]*5,z=[top+0.66,top+1,top+0.88,top+1,top+0.88],
                mode="lines",line=dict(color="#b07836",width=6),hoverinfo="name",name="Fuerza de tracción"),
            go.Scatter3d(x=[0.5,0.5,None,0.43,0.57,None,0.43,0.57],y=[-0.12]*8,
                z=[0.68,top,None,0.68,0.68,None,top,top],mode="lines",line=dict(color="#42765c",width=4),
                hoverinfo="name",name="Medición de longitud"),
            box(0.28,0.4,-0.12,0.12,0.78,0.9,"#183b50","Sensor inferior del extensómetro"),
            box(0.28,0.4,-0.12,0.12,top-0.22,top-0.1,"#183b50","Sensor superior del extensómetro")]
    fig=go.Figure(data=static+moving(0))
    indices=list(range(len(static),len(static)+9))
    fig.frames=[go.Frame(name=str(i),data=moving(i/40),traces=indices) for i in range(41)]
    fig.update_layout(height=440,margin=dict(l=0,r=0,t=0,b=0),showlegend=False,
        hoverlabel=dict(namelength=-1, font=dict(family="Segoe UI, Arial, sans-serif",size=13)),
        paper_bgcolor="#f3f1e9",font=dict(color="#3c5143"),
        scene=dict(bgcolor="#f3f1e9",xaxis=dict(visible=False,range=[-2.7,2.7]),
            yaxis=dict(visible=False,range=[-1.5,1.5]),zaxis=dict(visible=False,range=[-0.2,5.7]),
            aspectmode="manual",aspectratio=dict(x=1,y=0.6,z=1.2),
            camera=dict(eye=dict(x=1.0,y=-1.55,z=0.65),center=dict(x=0,y=0,z=-0.04))),uirevision="laboratorio-joel")
    return fig


def machine_html(result,amplification=1000):
    """Presentación autocontenida: sin CDN, red ni ecuaciones físicas en JS."""
    from plotly.offline import get_plotlyjs
    assets=Path(__file__).with_name("assets")
    p,r=result["params"],result["results"]
    states=[dict(force=f"{format_strain(p['force_N']*i/40)} N",
                 elongation=f"{format_strain(r['elongation_m']*i/40*1000)} mm",
                 stress=f"{format_strain(r['stress_Pa']*i/40/1e6)} MPa",
                 strain=format_strain(r['strain']*i/40), percentage=f"{format_strain(i*2.5)} %") for i in range(41)]
    payload=json.dumps(dict(figure=json.loads(machine_figure(result,amplification).to_json()),states=states,
                            amplification=f"{amplification:g}"),ensure_ascii=False).replace("</","<\\/")
    return ((assets/"lab.html").read_text(encoding="utf-8")
            .replace("/* LAB_CSS */",(assets/"lab.css").read_text(encoding="utf-8"))
            .replace("/* PLOTLY_LIBRARY */",get_plotlyjs()).replace("/* LAB_DATA */",payload)
            .replace("/* LAB_JS */",(assets/"lab.js").read_text(encoding="utf-8")))
