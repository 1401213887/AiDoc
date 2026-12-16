extends Node3D

var camera := Camera3D.new()
var rock := ShaderMaterial.new()
var ground := ShaderMaterial.new()
var fixed := StaticBody3D.new()
var walker := CharacterBody3D.new()
var walking := false
var mid := Node3D.new()
var high := Node3D.new()
var mass := Node3D.new()
var sun := DirectionalLight3D.new()
var clay := false
var shots := [
	[Vector3(4.7,2.35,11.9),Vector3(0,4.62,0),57.0],
	[Vector3(1.07,1.14,2.37),Vector3(2.58,1.07,.52),49.0],
	[Vector3(1.25,5.56,2.54),Vector3(2.47,5.84,.42),43.0],
	[Vector3(-1.52,7.25,4.5),Vector3(.25,9.33,.49),50.0],
	[Vector3(3.64,1.78,-6.8),Vector3(-5.34,4.78,-21.),67.0],
	[Vector3(-2.1,2.19,-2.77),Vector3(-2.49,1.55,-.48),51.0]
]

func asset(path:String) -> Node:
	var doc:=GLTFDocument.new()
	var state:=GLTFState.new()
	var err:=doc.append_from_buffer(FileAccess.get_file_as_bytes("res://"+path+".glb"),"res://",state)
	assert(err==OK)
	var model=doc.generate_scene(state)
	for mesh in model.find_children("*","MeshInstance3D",true,false):
		mesh.material_override=rock
	return model

func shader(path:String) -> Shader:
	var sh:=Shader.new()
	sh.code=FileAccess.get_file_as_string("res://"+path+".gdshader")
	return sh

func _ready():
	rock.shader=shader("relief")
	ground.shader=rock.shader
	ground.set_shader_parameter("floor_mat",true)
	var world := WorldEnvironment.new()
	var env := Environment.new()
	world.environment = env
	env.background_mode = Environment.BG_SKY
	env.sky=Sky.new()
	var s:=ShaderMaterial.new()
	s.shader=shader("sky")
	env.sky.sky_material=s
	env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color=Color(.6,.718,.817)
	env.ambient_light_energy=.66
	env.tonemap_mode=Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure=.97
	env.fog_enabled=true
	env.fog_light_color=Color(.55,.62,.60)
	env.fog_density=.011
	env.fog_sky_affect=.08
	env.ssao_enabled=true
	env.ssao_radius=.65
	env.ssao_intensity=2.7
	env.ssao_detail=.86
	add_child(world)
	sun.light_energy=2.44
	sun.light_color=Color(1.,.865,.673)
	sun.shadow_enabled=true
	sun.directional_shadow_max_distance=48
	sun.shadow_bias=.026
	sun.shadow_normal_bias=.66
	add_child(sun)
	sun.position=Vector3(-11,9,5.8)
	sun.look_at(Vector3.ZERO)
	var floor_mesh:=PlaneMesh.new()
	floor_mesh.size=Vector2(120,120)
	var floor_inst:=MeshInstance3D.new()
	floor_inst.mesh=floor_mesh
	floor_inst.material_override=ground
	add_child(floor_inst)
	add_child(high)
	add_child(mass)
	add_child(mid)
	mid.visible=false
	mass.visible=false
	var settings=JSON.parse_string(FileAccess.get_file_as_string("res://bay.json"))
	var pitch=float(settings.opening_m)+2.*float(settings.pier_m)+.32
	var half=1.5*pitch+.84
	for holder in [high,mid,mass]:
		var source=asset("cut_stone" if holder==high else ("mid" if holder==mid else "mass"))
		for row in range(4):
			var rot=Basis(Vector3.UP,row*PI*.5)
			for col in range(-1,2):
				var arch=source.duplicate()
				holder.add_child(arch)
				arch.transform=Transform3D(rot,rot*Vector3(col*pitch,0,half)-Vector3(0,0,half))
		source.free()
	init_walk(pitch,half,settings.opening_m,settings.pier_m)
	add_child(camera)
	camera.current=true
	camera.near=.035
	camera.far=180.
	go_to(0)

func go_to(i:int):
	walking=false
	camera.position=shots[i][0]
	camera.look_at(shots[i][1])
	camera.fov=shots[i][2]

func toggle_detail():
	set_mesh(0 if mass.visible else 2)

func toggle_clay():
	clay=not clay
	rock.set_shader_parameter("clay",clay)

func _input(event):
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode>=KEY_1 and event.keycode<=KEY_6: go_to(event.keycode-KEY_1)
		if event.keycode==KEY_B: toggle_detail()
		if event.keycode==KEY_M: set_mesh(0 if mid.visible else 1)
		if event.keycode==KEY_F:
			walking=not walking
			if walking:
				walker.position=Vector3(0,.015,5.5)
				camera.rotation=Vector3.ZERO
		if event.keycode==KEY_C: toggle_clay()
		if event.keycode==KEY_TAB:get_tree().change_scene_to_file.call_deferred("res://main.tscn")
	if event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		camera.rotate_y(-event.relative.x*.003)
		camera.rotation.x=clamp(camera.rotation.x-event.relative.y*.003,-1.54,1.54)

func _process(dt):
	if walking:return
	var dir := Vector3(float(Input.is_key_pressed(KEY_D))-float(Input.is_key_pressed(KEY_A)),float(Input.is_key_pressed(KEY_E))-float(Input.is_key_pressed(KEY_Q)),float(Input.is_key_pressed(KEY_S))-float(Input.is_key_pressed(KEY_W)))
	camera.position+=camera.basis*dir.normalized()*dt*(12.0 if Input.is_key_pressed(KEY_SHIFT) else 2.8)


func set_mesh(mode: int):
	for holder in [high,mid,mass]: holder.visible = false
	[high,mid,mass][mode].visible=true

func add_box(at:Vector3, size:Vector3, basis:Basis):
	var col:=CollisionShape3D.new()
	var shape:=BoxShape3D.new()
	shape.size=size
	col.shape=shape
	fixed.add_child(col)
	col.transform=Transform3D(basis,at)

func init_walk(pitch:float, half:float, w:float, pier:float):
	add_child(fixed)
	add_box(Vector3(0,-.15,0),Vector3(120,.3,120),Basis.IDENTITY)
	for row in 4:
		var rot:=Basis(Vector3.UP,PI*.5*row)
		for col in range(-1,2):
			for side in [-1,1]:
				var centre=rot*Vector3(col*pitch+side*(w+ pier)*.5,0,half)-Vector3(0,0,half)
				add_box(centre+Vector3.UP*2.7,Vector3(pier*1.07,5.4,1.55),rot)
				add_box(centre+Vector3.UP*.32,Vector3(pier*1.20,.64,1.61),rot)
	var col:=CollisionShape3D.new()
	var cap:=CapsuleShape3D.new()
	cap.radius=.34
	cap.height=1.80
	col.shape=cap
	col.position.y=.90
	walker.add_child(col)
	add_child(walker)
	walker.position=Vector3(0,.015,5.5)

func _physics_process(_dt):
	if not walking:return
	var dir:=Vector3(float(Input.is_key_pressed(KEY_D))-float(Input.is_key_pressed(KEY_A)),0,float(Input.is_key_pressed(KEY_S))-float(Input.is_key_pressed(KEY_W)))
	var motion:=Basis(Vector3.UP,camera.rotation.y)*dir.normalized()
	walker.velocity=motion*(4.8 if Input.is_key_pressed(KEY_SHIFT) else 2.3)
	walker.velocity.y=-1.
	walker.move_and_slide()
	camera.position=walker.position+Vector3.UP*1.64

