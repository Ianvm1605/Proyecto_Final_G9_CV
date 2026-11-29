"""Pruebas de funciones y controladores con contexto OpenGL real y ventana oculta."""
import sys,os,math,json,traceback,inspect,time,argparse
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument('--project',type=Path,required=True)
parser.add_argument('--output',type=Path,default=Path.cwd()/'resultados_pruebas')
args=parser.parse_args()
sys.path.insert(0,str(args.project.resolve()))
os.environ['SDL_AUDIODRIVER']='dummy';os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
import pygame
from OpenGL.GL import *
from park3d.app import ParkApplication
from park3d.scene.park import ParkModel
from park3d.geometry import raster,clipping,curves,hull,transforms,transforms3d,color_models,csg,surfaces,brep
from park3d.rendering import studio
from park3d.scenery import architecture
import tempfile
from park3d.assets import load_texture
OUT=args.output.resolve();OUT.mkdir(parents=True,exist_ok=True)
visited={}
prefix=str(args.project.resolve()).lower()
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_filename.lower().startswith(prefix):
        key=str(Path(frame.f_code.co_filename).relative_to(args.project.resolve())).replace('\\','/')+':'+frame.f_code.co_name
        visited[key]=visited.get(key,0)+1
# Los casos registran resultados por función pública sin perfilar cada vértice.
mode=pygame.display.set_mode
pygame.display.set_mode=lambda size,flags,*a,**kw:mode(size,flags|pygame.HIDDEN,*a,**kw)
app=ParkApplication()
r=app.renderer
results=[]
def test(name,fn):
    try:
        value=fn()
        if value is False:raise AssertionError('Comprobación devolvió False')
        results.append({'name':name,'status':'pass','detail':str(value)[:300]})
    except Exception as exc:
        results.append({'name':name,'status':'fail','detail':str(exc),'trace':traceback.format_exc()})
    (OUT/'functional_progress.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(results[-1]['status'],name,flush=True)
def check(condition,message='Resultado inesperado'):
    if not condition:raise AssertionError(message)
def key(k):app._handle_key(k)
def event(t,**kw):app._handle_event(pygame.event.Event(t,kw))
def draw():
    if app.view=='park':r.render_park(app.park,app.camera,app.rider_camera)
    elif app.view=='editor':r.render_editor(app.park,app.clip_demo)
    elif app.view=='lessons':r.render_lessons()
    else:r.render_help()
    glFinish();check(glGetError()==GL_NO_ERROR,'Error OpenGL')
def click_action(action,view):
    app._act(view)
    choices=list(r._navigation_items())
    rects={a:b for a,_,_,b in choices}
    if view=='park':rects.update(dict(r._park_items(app.rider_camera)))
    if view=='editor':rects.update(dict(r._editor_buttons()))
    x,y,w,h=rects[action]
    pw,ph=r.physical_size
    pos=(round((x+w/2)*pw/r.width),round((y+h/2)*ph/r.height))
    event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos)
    event(pygame.MOUSEBUTTONUP,button=1,pos=pos)
def feature_key(view,k,attr):
    app._act(view);before=getattr(r,attr);key(k);check(getattr(r,attr)!=before);draw();key(k);check(getattr(r,attr)==before)
test('Inicio y renderizado de parque',draw)
for k,view in [(pygame.K_p,'park'),(pygame.K_e,'editor'),(pygame.K_a,'lessons'),(pygame.K_h,'help')]:
    def run(k=k,view=view):key(k);check(app.view==view);draw()
    test('Navegación de teclado '+view,run)
for view in ['park','editor','lessons','help']:
    def run(view=view):click_action(view,'park');check(app.view==view);draw()
    test('Navegación por botón '+view,run)
for k,attr in [(pygame.K_t,'show_texture'),(pygame.K_l,'day_mode'),(pygame.K_o,'perspective'),(pygame.K_m,'wireframe'),(pygame.K_z,'depth_test'),(pygame.K_g,'smooth_shading')]:
    test('Alternancia con tecla '+attr,lambda k=k,attr=attr:feature_key('park',k,attr))
for action,attr in [('texture','show_texture'),('lighting','day_mode'),('projection','perspective'),('mesh','wireframe')]:
    def run(action=action,attr=attr):
        app.rider_camera=False;before=getattr(r,attr);click_action(action,'park');check(getattr(r,attr)!=before);draw();app._act(action)
    test('Alternancia con botón '+action,run)
def pause_test():
    app._act('park');app.park.paused=False;key(pygame.K_SPACE)
    state=(app.park.ride_progress,app.park.wheel_angle,app.park.carousel_angle,app.park.elapsed)
    app.park.tick(.5);check(state==(app.park.ride_progress,app.park.wheel_angle,app.park.carousel_angle,app.park.elapsed))
    click_action('pause','park');check(not app.park.paused);app.park.tick(.5);check(state[0]!=app.park.ride_progress)
test('Pausa reanudación y avance de atracciones',pause_test)
for i,k in enumerate([pygame.K_1,pygame.K_2,pygame.K_3]):
    def run(i=i,k=k):
        app._act('park');key(k);check(r.selected_ride==i and not app.rider_camera);key(pygame.K_c);check(app.rider_camera)
        eye,target,fov=r.onboard_view(app.park);check(all(math.isfinite(v) for v in (*eye,*target,fov)));draw();key(pygame.K_c);check(not app.rider_camera)
    test('Selección y cámara de atracción '+str(i+1),run)
    def run(i=i):click_action('ride'+str(i),'park');check(r.selected_ride==i);click_action('camera','park');check(app.rider_camera);draw();click_action('camera','park');check(not app.rider_camera)
    test('Botones de atracción y subir bajar '+str(i+1),run)
for i,n in [(0,1),(1,12),(2,8)]:
    def run(i=i,n=n):
        app._focus(i);app._act('camera');initial=r.onboard_seats[i]
        for _ in range(n):key(pygame.K_TAB);draw()
        check(r.onboard_seats[i]==initial)
    test('Ciclo completo de asientos '+str(i+1),run)
def projection_onboard():
    app._focus(0);app._act('camera');check(app.rider_camera);key(pygame.K_o);check(not app.rider_camera and not r.perspective);draw();r.perspective=True
test('Proyección desde cámara a bordo',projection_onboard)
for k in [pygame.K_F11,pygame.K_i]:
    def run(k=k):
        app._act('park');r.immersive=False;key(k);check(r.immersive);draw();key(pygame.K_ESCAPE);check(not r.immersive and app.running)
    test('Modo inmersivo tecla '+str(k),run)
def home():
    app._focus(2);key(pygame.K_HOME);check(r.selected_ride is None and not app.rider_camera);app._focus(1);click_action('overview','park');check(r.selected_ride is None)
test('Inicio y botón vista general',home)
def speed():
    app._act('park')
    for _ in range(40):key(pygame.K_PLUS)
    check(app.park.ride_speed==.25)
    for _ in range(40):key(pygame.K_MINUS)
    check(app.park.ride_speed==.01)
    for k in [pygame.K_RIGHTBRACKET,pygame.K_EQUALS,pygame.K_KP_PLUS]:
        before=app.park.ride_speed;key(k);check(app.park.ride_speed>before)
    for k in [pygame.K_LEFTBRACKET,pygame.K_KP_MINUS]:
        before=app.park.ride_speed;key(k);check(app.park.ride_speed<before)
    for a in ['faster','slower']:click_action(a,'park')
test('Velocidad límites aliases y botones',speed)
def camera_drag():
    app._focus(None);app._act('park');before=app.camera['yaw']
    event(pygame.MOUSEBUTTONDOWN,button=1,pos=(300,300));event(pygame.MOUSEMOTION,rel=(100,-40),pos=(400,260));event(pygame.MOUSEBUTTONUP,button=1,pos=(400,260))
    check(app.camera['yaw']!=before and not app.dragging_camera)
    for n in [100,-100]:event(pygame.MOUSEWHEEL,y=n);check(8<=app.camera_goal['distance']<=58)
    app._update_camera(.1);draw()
test('Órbita zoom y suavizado de cámara',camera_drag)
def onboard_drag():
    app._focus(0);app._act('camera');event(pygame.MOUSEBUTTONDOWN,button=1,pos=(300,300));event(pygame.MOUSEMOTION,rel=(10000,10000),pos=(310,310));event(pygame.MOUSEBUTTONUP,button=1,pos=(310,310))
    check(abs(r.onboard_yaw)<=1.45 and abs(r.onboard_pitch)<=.62);draw();r.reset_onboard_look();check(r.onboard_yaw==r.onboard_pitch==0)
test('Mirada a bordo y límites angulares',onboard_drag)
def layers():
    app._act('editor');r.reset_editor_demos()
    for expected in [1,2,3,4,5,6,7,8,9,0]:key(pygame.K_b);check(r.editor_layer==expected);draw()
test('Diez capas del editor con teclado',layers)
def layers_buttons():
    app._act('editor');before=r.editor_layer;click_action('layer','editor');check(r.editor_layer==(before+1)%10);draw()
test('Capas con botón',layers_buttons)
def transforms_cycle():
    app._act('editor');r.editor_layer=3;r.editor_transform=0
    for i in range(6):key(pygame.K_x);check(r.editor_transform==(i+1)%6);draw()
    r.editor_layer=4;r.editor_transform3d=0
    for i in range(4):click_action('transform','editor');check(r.editor_transform3d==(i+1)%4);draw()
test('Todas las transformaciones 2D y 3D',transforms_cycle)
def clips():
    app._act('editor');app.clip_demo=False
    for k in [pygame.K_v,pygame.K_c]:key(k);draw()
    check(not app.clip_demo);click_action('clip','editor');check(app.clip_demo);draw()
test('Recorte teclas y botón',clips)
test('Antialiasing con tecla',lambda:feature_key('editor',pygame.K_f,'antialias'))
def aa_button():
    before=r.antialias;click_action('aa','editor');check(r.antialias!=before);draw()
test('Antialiasing con botón',aa_button)
def add_point():
    app._act('reset');app._act('editor');n=len(app.park.user_points)
    x,y=r.world_to_editor((0,0));event(pygame.MOUSEBUTTONDOWN,button=1,pos=(round(x),round(y)));event(pygame.MOUSEBUTTONUP,button=1,pos=(round(x),round(y)))
    check(len(app.park.user_points)==n+1);draw()
test('Añadir punto con clic y recalcular Graham',add_point)
def drag_control():
    r.editor_layer=0;before=app.park.control_points[0];x,y=r.world_to_editor(before)
    event(pygame.MOUSEBUTTONDOWN,button=1,pos=(round(x),round(y)));check(app.drag_control==0)
    event(pygame.MOUSEMOTION,pos=(round(x+20),round(y-10)),rel=(20,-10));event(pygame.MOUSEBUTTONUP,button=1,pos=(round(x+20),round(y-10)))
    check(app.park.control_points[0]!=before and app.drag_control is None);draw()
test('Arrastrar control y reconstruir circuito',drag_control)
def height():
    r.editor_layer=0;r.editor_selected_control=0
    for k,delta in [(pygame.K_RIGHTBRACKET,.25),(pygame.K_LEFTBRACKET,-.25),(pygame.K_PLUS,.25),(pygame.K_MINUS,-.25),(pygame.K_KP_PLUS,.25),(pygame.K_KP_MINUS,-.25)]:
        before=app.park.track_heights[0];key(k);check(abs(app.park.track_heights[0]-(before+delta))<1e-9)
    draw()
test('Edición de altura con todos los aliases',height)
def limits():
    app.park.move_control_point(0,(500,-500));check(app.park.control_points[0]==(18.5,-18.5))
    app.park.move_control_height(0,999);check(app.park.track_heights[0]==8.3)
    app.park.move_control_height(0,-999);check(app.park.track_heights[0]==1.3)
    for i in range(30):app.park.add_editor_point((i,i))
    check(len(app.park.user_points)==20)
test('Límites de control altura y lista de puntos',limits)
def reset():
    click_action('reset','editor');check(len(app.park.user_points)==7 and r.editor_layer==0 and r.editor_selected_control is None and not app.clip_demo)
    r.editor_layer=4;r.editor_transform3d=2;key(pygame.K_r);check(r.editor_transform3d==0);draw()
test('Restauración con botón y tecla',reset)
def scaling():
    for size in [(1360,820),(980,650),(800,500),(480,320),(1800,1000)]:
        event(pygame.VIDEORESIZE,w=size[0],h=size[1]);check(r.physical_size==size)
        p=(3,-4);check(math.dist(r.editor_to_world(r.world_to_editor(p)),p)<1e-8)
        draw()
    event(pygame.VIDEORESIZE,w=0,h=0);check(r.physical_size==(1800,1000))
    r.resize(pygame.display.get_window_size())
test('Redimensionado lógico y conversión de coordenadas',scaling)
def depth():
    for flag in [False,True]:
        r.depth_test=flag;r._begin_scene(app.park,app.camera,False);check(bool(glIsEnabled(GL_DEPTH_TEST))==flag)
    r.depth_test=True
test('Estado real de profundidad durante la escena',depth)
def shade():
    for flag in [False,True]:
        r.smooth_shading=flag;r._begin_scene(app.park,app.camera,False);check(glGetIntegerv(GL_SHADE_MODEL)==(GL_SMOOTH if flag else GL_FLAT))
test('Estado real de sombreado plano y suave',shade)
def texture():
    handle=load_texture(args.project/'assets/textures/brick_sample.png');check(bool(glIsTexture(handle)));glDeleteTextures([handle])
test('Carga real de textura PNG',texture)
def shadows():
    app._act('park');app._focus(0)
    for stencil in [False,True]:r.stencil_available=stencil;r.day_mode=True;draw()
    r.day_mode=False;draw();r.day_mode=True
test('Escena día noche y alternativa sin stencil',shadows)
def raster_octants():
    for fn in [raster.basic_line,raster.dda_line,raster.bresenham_line]:
        for end in [(5,3),(-5,3),(5,-3),(-5,-3),(0,5),(5,0),(0,0)]:
            pts=fn((0,0),end);check(pts[0]==(0,0) and pts[-1]==end)
    for end in [(5,3),(-5,3),(0,5),(5,0)]:check(all(0<c<=1 for _,_,c in raster.coverage_line((0,0),end)))
    for fn in [raster.bresenham_circle,raster.midpoint_circle]:
        check(fn((0,0),0)==[(0,0)])
        try:fn((0,0),-1)
        except ValueError:pass
        else:raise AssertionError('Radio negativo aceptado')
test('Rasterización octantes degenerados y validaciones',raster_octants)
def clip_edges():
    bounds=(-1,-1,1,1)
    check(clipping.cohen_sutherland((-2,0),(2,0),bounds)==((-1,0),(1,0)))
    check(clipping.cohen_sutherland((0,-2),(0,2),bounds)==((0,-1),(0,1)))
    check(clipping.cohen_sutherland((2,2),(3,3),bounds) is None)
    check(clipping.cohen_sutherland((0,0),(0,0),bounds)==((0,0),(0,0)))
test('Recorte aceptación rechazo y ejes',clip_edges)
def geometry_curves():
    controls=[(0,0),(1,2),(3,2),(4,0)]
    check(curves.bezier_point(controls,0)==controls[0] and curves.bezier_point(controls,1)==controls[-1])
    check(math.dist(curves.bspline_point(controls,0),curves.bspline_point(controls,1))<1e-9)
    check(len(curves.sample_bezier(controls,20))==21 and len(curves.sample_bspline(controls,20,False))==21)
    check(len(curves.koch_curve((0,0),(9,0),3))==65)
    try:curves.bspline_point(controls[:3],.5)
    except ValueError:pass
    else:raise AssertionError('Se aceptaron tres controles cúbicos')
test('Curvas extremos cierre y muestras',geometry_curves)
def matrices():
    m=transforms.multiply3(transforms.translate2(1,2),transforms.rotate2(90));q=transforms.transform2((1,0),m);check(math.dist(q,(1,3))<1e-9)
    check(transforms.transform2((2,3),transforms.shear2(1,0))==(5,3))
    for rotate in [transforms3d.rotation_x,transforms3d.rotation_y,transforms3d.rotation_z]:
        m=transforms3d.multiply4(rotate(-37),rotate(37));check(math.dist(transforms3d.transform_point((1,2,3),m),(1,2,3))<1e-9)
    m=transforms3d.multiply4(transforms3d.translation3(1,0,0),transforms3d.scale3(2,3,4));check(transforms3d.transform_point((1,1,1),m)==(3,3,4))
test('Matrices 2D 3D composición y giros inversos',matrices)
def colors():
    for rgb in [(0,0,0),(1,1,1),(1,0,0),(0,1,0),(0,0,1),(.2,.3,.4)]:check(math.dist(color_models.hsv_to_rgb(color_models.rgb_to_hsv(rgb)),rgb)<1e-12)
    for fn,value in [(color_models.rgb_to_hsv,(-1,0,0)),(color_models.hsv_to_rgb,(0,2,1))]:
        try:fn(value)
        except ValueError:pass
        else:raise AssertionError('Canales fuera de rango aceptados')
test('Color conversión ida vuelta y límites',colors)
def hull_test():
    check(hull.graham_scan([])==[]);check(hull.graham_scan([(0,0)])==[(0,0)])
    check(set(hull.graham_scan([(0,0),(1,0),(2,0)]))=={(0,0),(2,0)})
test('Graham vacío único y colineal',hull_test)
def model():
    p=ParkModel();check(math.dist(p.track_3d[0],p.track_3d[-1])==0)
    check(all(b>a for a,b in zip(p.track_distances,p.track_distances[1:])))
    for t in [-1.5,0,.25,.99,3.2]:
        check(math.dist(p.track_position(t),p.track_position(t+1))<1e-8)
        p.track_bank();p.wagon_pose();p.coaster_pose(t)
    try:ParkModel(track_heights=[1])
    except ValueError:pass
    else:raise AssertionError('Alturas incompletas aceptadas')
test('Modelo periodicidad orientación y validación de alturas',model)
def exit_path():
    app.running=True;app._act('park');r.immersive=False;app.rider_camera=True;key(pygame.K_ESCAPE);check(not app.rider_camera and app.running)
    key(pygame.K_ESCAPE);check(not app.running);app.running=True;event(pygame.QUIT);check(not app.running)
test('Salida Esc a bordo Esc final y cierre de ventana',exit_path)
def csg_operations():
    a,b=csg.Circle(0,0,1),csg.Box(1,0,1,1)
    check((a|b).contains((1.8,0)) and not a.contains((1.8,0)))
    check((a&b).contains((0.5,0)) and not (a&b).contains((-0.5,0)) and not (a&b).contains((1.8,0)))
    check((a-b).contains((-0.5,0)) and not (a-b).contains((0.5,0)))
    check(abs(a.distance((2,0))-1)<1e-12 and abs(b.distance((1,0))+1)<1e-12)
    solid=csg.Extrusion(a-csg.Circle(0,0,0.5),0,2)
    check(solid.contains((0.75,0,1)) and not solid.contains((0.25,0,1)) and not solid.contains((0.75,0,2.5)))
test('CSG unión intersección diferencia y extrusión',csg_operations)
def csg_boundary():
    segments,triangles=csg.polygonize(csg.Circle(0,0,1),(-1.5,-1.5,1.5,1.5),0.03)
    check(abs(csg.area(triangles)-math.pi)<0.01*math.pi)
    check(abs(sum(math.dist(p,q) for p,q in segments)-2*math.tau/2)<0.01*math.tau)
test('CSG frontera y área por marching squares',csg_boundary)
def vault():
    architecture.vault_mesh.cache_clear()
    segments,triangles=architecture.vault_mesh()
    expected=math.pi/2*(architecture.VAULT_OUTER**2-architecture.VAULT_INNER**2)
    check(abs(csg.area(triangles)-expected)<0.01*expected)
    p=architecture.VAULT_PROFILE;base=architecture.VAULT_BASE
    check(p.contains((0,base+1.9)) and not p.contains((0,base+1.0)) and not p.contains((0,base-0.1)))
    for a,b in segments:
        n=csg.gradient(p,((a[0]+b[0])/2,(a[1]+b[1])/2));check(abs(math.hypot(*n)-1)<1e-6)
    return {'segmentos':len(segments),'triangulos':len(triangles)}
test('Bóveda generada desde el árbol CSG',vault)
def patch():
    net=[[(i,0.3*i*j,j) for j in range(4)] for i in range(4)]
    check(surfaces.bezier_patch_point(net,0,0)==net[0][0] and surfaces.bezier_patch_point(net,1,1)==net[3][3])
    flat=[[(i,2.0,j) for j in range(4)] for i in range(4)]
    check(abs(surfaces.bezier_patch_point(flat,.37,.81)[1]-2)<1e-12 and abs(abs(surfaces.bezier_patch_normal(flat,.4,.6)[1])-1)<1e-12)
    su,sv=surfaces.bezier_patch_tangents(net,.3,.6);h=1e-6
    numeric=[(a-b)/(2*h) for a,b in zip(surfaces.bezier_patch_point(net,.3+h,.6),surfaces.bezier_patch_point(net,.3-h,.6))]
    check(math.dist(su,numeric)<1e-5)
    check(len(surfaces.sample_patch(net,4,5))==5 and len(surfaces.sample_patch(net,4,5)[0])==6)
test('Superficie de Bézier extremos plano y derivadas',patch)
def editor_new_layers():
    app._act('editor');r.reset_editor_demos();r.editor_layer=6
    for i in range(3):key(pygame.K_x);check(r.editor_patch==(i+1)%3);draw()
    r.editor_layer=7
    for i in range(4):click_action('transform','editor');check(r.editor_csg==i);draw()
test('Capas de superficie y CSG con tecla y botón',editor_new_layers)
def oblique_label():
    import inspect
    text=inspect.getsource(studio.EditorMixin._studio_legend)
    check('proyección oblicua' in text and 'isométrica' not in text)
test('Rótulo de proyección oblicua del cubo',oblique_label)
def texture_errors():
    folder=Path(tempfile.mkdtemp());broken=folder/'roto.png';broken.write_bytes(b'no es una imagen')
    check(load_texture(broken) is None and load_texture(folder/'falta.png') is None)
    handle=load_texture(args.project/'assets/textures/brick_sample.png');check(bool(glIsTexture(handle)));glDeleteTextures([handle])
test('Textura dañada o ausente sin interrumpir la app',texture_errors)
def polygon_clip():
    square=[(0,0),(10,0),(10,10),(0,10)]
    check(clipping.sutherland_hodgman([(-5,2),(5,2),(5,8),(-5,8)],square)==[(0.0,2.0),(5,2),(5,8),(0.0,8.0)])
    check(abs(clipping.polygon_area(clipping.sutherland_hodgman([(-5,-5),(15,5),(5,15)],square))-87.5)<1e-9)
    check(clipping.sutherland_hodgman([(20,20),(30,20),(25,30)],square)==[])
    check(abs(clipping.polygon_area(clipping.sutherland_hodgman(square,square[::-1]))-100)<1e-9)
    hull_window=ParkModel().hull;zone=[(-7,6),(7,6),(9,17),(-9,17)]
    clipped=clipping.sutherland_hodgman(zone,hull_window)
    check(0<clipping.polygon_area(clipped)<clipping.polygon_area(zone))
    try:clipping.sutherland_hodgman(zone,[(0,0),(1,1)])
    except ValueError:pass
    else:raise AssertionError('Ventana degenerada aceptada')
test('Recorte de polígonos Sutherland-Hodgman',polygon_clip)
def fill():
    def inside(polygon,x,y):
        result=False
        for (ax,ay),(bx,by) in zip(polygon,polygon[1:]+polygon[:1]):
            if (ay>y)!=(by>y) and x<ax+(y-ay)*(bx-ax)/(by-ay):result=not result
        return result
    check(len(raster.scanline_fill([(0.25,0.25),(4.25,0.25),(4.25,3.25),(0.25,3.25)]))==12)
    for polygon in ([(0.3,0.2),(9.7,1.4),(6.1,8.8),(2.2,5.3)],[(0.5,0.5),(8.5,0.5),(8.5,8.5),(4.5,3.5),(0.5,8.5)],
                    [(5.2,0.3),(6.4,3.6),(9.8,3.7),(7.1,5.9),(8.2,9.6),(5.2,7.4),(2.2,9.6),(3.3,5.9),(0.6,3.7),(4.0,3.6)]):
        filled=set(raster.scanline_fill(polygon))
        expected={(x,y) for x in range(-1,12) for y in range(-1,12) if inside(polygon,x,y)}
        check(filled==expected,'Relleno distinto de la regla par-impar')
    check(raster.scanline_fill([(0,0),(1,1)])==[])
test('Relleno scan-line frente a la regla par-impar',fill)
def brep_topology():
    results={}
    for name,solid,chi,genus in (('caja',brep.box(1,2,3),2,0),('caseta',brep.kiosk(),2,0),('tunel',brep.frame(),0,1)):
        report=solid.report();check(report['valid'] and report['chi']==chi and report['genus']==genus)
        for half,face in solid.half_edges.items():check(solid.twin(half) is not None and solid.twin(half)!=face)
        results[name]=(report['V'],report['E'],report['F'])
    check(results['caseta']==(10,15,7) and results['tunel']==(16,32,16))
    box=brep.box(1,1,1)
    opened=brep.BRep(box.vertices,box.faces[:-1]).report();check(not opened['closed'] and opened['open_edges']==4)
    flipped=brep.BRep(box.vertices,[box.faces[0][::-1]]+box.faces[1:]).report();check(flipped['closed'] and not flipped['oriented'])
    return results
test('B-rep semiaristas y fórmula de Euler',brep_topology)
def zones_brep_layers():
    app._act('reset');app._act('editor');r.editor_layer=8
    for i in range(2):key(pygame.K_x);check(r.editor_zone_window==(i+1)%2);draw()
    n=len(app.park.user_points);x,y=r.world_to_editor((0,0))
    event(pygame.MOUSEBUTTONDOWN,button=1,pos=(round(x),round(y)));event(pygame.MOUSEBUTTONUP,button=1,pos=(round(x),round(y)))
    check(len(app.park.user_points)==n+1);draw()
    r.editor_layer=9
    for i in range(3):click_action('transform','editor');check(r.editor_brep==(i+1)%3);draw()
test('Capas de zonas y B-rep con tecla, botón y clic',zones_brep_layers)
sys.setprofile(None)
pygame.quit()
payload={'date':time.strftime('%Y-%m-%d'),'project':str(args.project.resolve()),'tests':results,'passed':sum(t['status']=='pass' for t in results),'failed':sum(t['status']=='fail' for t in results),'visited_functions':visited}
(OUT/'functional_results.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'passed':payload['passed'],'failed':payload['failed'],'tests':[{k:v for k,v in t.items() if k!='trace'} for t in results]},ensure_ascii=True,indent=2))
