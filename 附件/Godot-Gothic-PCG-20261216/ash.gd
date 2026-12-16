extends Node3D

var rng := RandomNumberGenerator.new()
var noise := FastNoiseLite.new()
var stone: ShaderMaterial
var earth: ShaderMaterial
var slate: ShaderMaterial
var paving: ShaderMaterial
var cam := Camera3D.new()
var gallery: Node
var use_low := false
var views := [
	[Vector3(7.7, 2.6, 33), Vector3(-1.2, 8.15, 2), 57.0],
	[Vector3(-1.15, 1.76, 9.0), Vector3(-0.65, 5.18, -10), 62.0],
	[Vector3(27, 12.8, 41), Vector3(1., 12.55, 0), 51.0],
	[Vector3(4.65, 4.25, -12), Vector3(-8.5, 19.2, -90), 62.0],
]

func make_shader(file: String) -> Shader:
	var shader := Shader.new()
	shader.code = FileAccess.get_file_as_string("res://"+file+".gdshader")
	return shader

func mat(shader: Shader, k: int) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader=shader
	material.set_shader_parameter("kind",k)
	return material

func mount(mesh: Mesh, material: Material, at: Vector3) -> MeshInstance3D:
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	inst.material_override = material
	add_child(inst)
	inst.position = at
	return inst

func block(x:float, y:float, z:float, w:float, h:float, d:float, material:Material) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = Vector3(w,h,d)
	return mount(mesh,material,Vector3(x,y+h*.5,z))

func _ready():
	rng.seed = 317
	noise.seed = 221
	noise.frequency = .056
	var weather = make_shader("weather")
	stone = mat(weather,0)
	paving = mat(weather,1)
	earth = mat(weather,2)
	slate = mat(weather,3)
	var world := WorldEnvironment.new()
	var env := Environment.new()
	world.environment = env
	env.background_mode = Environment.BG_SKY
	env.sky = Sky.new()
	var sky_mat := ShaderMaterial.new()
	sky_mat.shader = make_shader("sky")
	env.sky.sky_material = sky_mat
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(.68,.751,.81)
	env.ambient_light_energy = .62
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = .91
	env.fog_enabled = true
	env.fog_light_color = Color(.48,.591,.596)
	env.fog_density = .0049
	env.fog_sky_affect = .12
	env.fog_sun_scatter = .008
	env.fog_height = -2.3
	env.fog_height_density = .087
	add_child(world)
	var sun := DirectionalLight3D.new()
	sun.light_energy = 2.6
	sun.light_color = Color(1,.803,.506)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 90
	add_child(sun)
	sun.position=Vector3(-29,23.8,-100)
	sun.look_at(Vector3.ZERO)
	load_gallery("res://arcade.glb")
	land()
	citadel()
	grow()
	ruins()
	for at in [Vector3(2.33,1.5,11.24),Vector3(-2.33,1.5,11.24),Vector3(-2.33,1.5,-8.63)]:
		brazier(at)
	add_child(cam)
	cam.far = 600
	cam.near = .08
	cam.current = true
	go_to(0)

func load_gallery(file: String):
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_buffer(FileAccess.get_file_as_bytes(file),"res://",state)
	if err!=OK:
		push_error("Could not load "+file)
		return
	if is_instance_valid(gallery): gallery.queue_free()
	gallery=doc.generate_scene(state)
	add_child(gallery)
	for m in gallery.find_children("*","MeshInstance3D",true,false):
		var key = m.name.to_lower()
		m.material_override = slate if ("crown" in key or "roof" in key) else (paving if "paving" in key or "tile" in key else stone)

func go_to(i):
	cam.position=views[i][0]
	cam.look_at(views[i][1])
	cam.fov = views[i][2]

func _input(event):
	if event is InputEventKey and event.pressed and not event.echo and event.keycode==KEY_TAB:
		get_tree().change_scene_to_file.call_deferred("res://close.tscn")
	if event is InputEventKey and event.pressed and not event.echo and event.keycode==KEY_V:
		use_low = not use_low
		load_gallery("res://low.glb" if use_low else "res://arcade.glb")
	if event is InputEventKey and event.pressed and event.keycode>=KEY_1 and event.keycode<=KEY_4:
		go_to(event.keycode-KEY_1)
	if event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		cam.rotate_y(-event.relative.x*.003)
		cam.rotation.x=clamp(cam.rotation.x-event.relative.y*.003,-1.54,1.54)

func _process(dt):
	var dir := Vector3(float(Input.is_key_pressed(KEY_D))-float(Input.is_key_pressed(KEY_A)),float(Input.is_key_pressed(KEY_E))-float(Input.is_key_pressed(KEY_Q)),float(Input.is_key_pressed(KEY_S))-float(Input.is_key_pressed(KEY_W)))
	cam.position+=cam.basis*dir.normalized()*dt*(20.0 if Input.is_key_pressed(KEY_SHIFT) else 6.0)

func terrain(x:float,z:float) -> float:
	var mask=smoothstep(0.,9.,maxf(absf(x)-6.8,absf(z)-13.4))
	var hill=noise.get_noise_2d(x,z)*1.9+noise.get_noise_2d(x*6.,z*6.)*.15
	var side=smoothstep(18.,70.,absf(x))*13.
	var valley=smoothstep(20.,55.,-z)*16.
	return -.114+mask*(hill+side-valley)
	
func land():
	var surf := SurfaceTool.new()
	surf.begin(Mesh.PRIMITIVE_TRIANGLES)
	for z in range(-72,57):
		for x in range(-84,85):
			surf.add_vertex(Vector3(x,terrain(x,z),z))
			var i=(z+72)*169+x+84
			if z<56 and x<84:
				for k in [0,1,169,1,170,169]: surf.add_index(i+k)
	surf.generate_normals()
	mount(surf.commit(),earth,Vector3.ZERO)
	var rock:=SphereMesh.new()
	rock.radial_segments=7
	rock.rings=3
	for i in 165:
		var x=rng.randf_range(-42,42)
		var z=rng.randf_range(-48,34)
		if absf(x)<8.3 or absf(x)<11 and z>13: continue
		var s=rng.randf_range(.3,3.5)
		var inst=mount(rock,paving,Vector3(x,terrain(x,z)-s*.22,z))
		inst.scale=Vector3(s*1.76,s*.65,s)
		inst.rotation=Vector3(rng.randf_range(-.4,.4),rng.randf_range(0,6),rng.randf_range(-.3,.3))
	for layer in 3:
		var shelf := SurfaceTool.new()
		shelf.begin(Mesh.PRIMITIVE_TRIANGLES)
		for j in 36:
			for i in 201:
				var x=(i-100)*3.1
				var z=-78.-j*3.7-101.*layer
				var slope = sin((j/35.)*PI)
				var ridge = noise.get_noise_2d(x*.239,z*.41)*42.+noise.get_noise_2d(x*1.7,z*.69)*6.
				var h=-28.+(40.+ridge+layer*16.+absf(x)*.16)*slope
				shelf.add_vertex(Vector3(x,h,z))
				if i<200 and j<35:
					for k in [0,201,1,1,201,202]: shelf.add_index(j*201+i+k)
		shelf.generate_normals()
		mount(shelf.commit(),slate,Vector3.ZERO)

func limb(p:Vector3, end:Vector3, radius:float, tip:float, material:Material):
	var stick:=CylinderMesh.new()
	stick.radial_segments=6
	stick.bottom_radius=radius
	stick.top_radius=tip
	stick.height=p.distance_to(end)
	var inst=mount(stick,material,(p+end)*.5)
	inst.quaternion=Quaternion(Vector3.UP,(end-p).normalized())

func branch(base:Vector3, axis:Vector3, r:float, depth:int):
	var top=base+axis
	limb(base,top,r,r*.64,slate)
	if depth<1: return
	var v=Vector3(rng.randf_range(-1.,1.),rng.randf_range(.12,.93),rng.randf_range(-1.,1.)).normalized()
	branch(top, (axis.normalized()+v*.62).normalized()*axis.length()*.82, r*.65,depth-1)
	var fork=axis.lerp(v*axis.length(),1.28)
	branch(top,fork*.61,r*.48,depth-1)
	if depth>=3: branch(top,Vector3(-v.x,.37,-v.z)*axis.length()*.68,r*.51,depth-2)

func ruins():
	for pos in [Vector2(-9.6,16.2),Vector2(13.4,8.3),Vector2(15.,-8.),Vector2(-14.,-17.),Vector2(-22.,-11.),Vector2(-27.,-7.),Vector2(14.8,19.)]:
		var x=pos.x
		var z=pos.y
		branch(Vector3(x,terrain(x,z)-.15,z),Vector3(rng.randf_range(-.6,.6),rng.randf_range(1.5,2.68),.12),.29,5)
	for i in 90:
		var z = rng.randf_range(12.,33.)
		var x = (1 if i%2 else -1)*rng.randf_range(2.5,7.)
		var size = rng.randf_range(.13,.67)
		var ob = block(x,terrain(x,z)-size*.18,z,size*1.52,size*.62,size,paving)
		ob.rotation = Vector3(rng.randf_range(-.27,.36),rng.randf_range(0.,6.),rng.randf_range(-.25,.3))
	for i in 14:
		var z=14.0+i*1.18
		for side in [-1.,1.]:
			if rng.randf()<.25: continue
			var x = side*.68+sin(z*.27)*.46
			var p=block(x,terrain(x,z)-.19,z,rng.randf_range(1.08,1.27),.28,rng.randf_range(.76,1.12),paving)
			p.rotation=Vector3(rng.randf_range(-.18,.18),rng.randf_range(-.088,.088),rng.randf_range(-.1,.1))
	for i in 18:
		var x=rng.randf_range(-40.,30.)
		var z=rng.randf_range(-106.,-91.)
		var w=rng.randf_range(3.,9.)
		var top=12.-absf(x+7.)*.3+rng.randf_range(-8.,2.)
		limb(Vector3(x*1.54,-26.,z+12),Vector3(x,top,z),w*2.,w,slate)
	for i in [0,1,5,6,7]:
		var start=Vector3(11.+i*7.5,7.75,-103.+i*1.75)
		var a=start
		for j in range(1,13):
			var t=j/12.
			var b=start+Vector3(t*7.5,3.45*sin(t*PI),1.75*t)
			var seg=block(0,0,0,.72,b.distance_to(a)+.26,4.55,slate)
			seg.position=(a+b)*.5
			seg.quaternion=Quaternion(Vector3.UP,(b-a).normalized())
			a=b
	for i in [0,1,2,5,6,7,8]:
		var x=11.+i*7.5
		var z=-103.+i*1.75
		block(x,12.7,z,1.2,rng.randf_range(1.8,3.3),5.2,slate)
		block(x,6.8,z,3.8,.64,5.2,slate)
	for i in 18:
		var x=-29+i*2.45
		block(x,17.,-107.9,1.22,rng.randf_range(1.4,2.4),1.6,slate)
	for x in [-29.,-17.,-7.,4.,12.]:
		var h = 37. if x==-7. else rng.randf_range(9.,19.)
		var z = -121. if x==-7. else -106.5
		limb(Vector3(x,9,z),Vector3(x,14+h,z),3.22,2.61,slate)
		limb(Vector3(x,13.6+h,z),Vector3(x,15.5+h,z),3.26,3.26,slate)
		limb(Vector3(x,15.5+h,z),Vector3(x,15.5+h+h*.52,z),3.28,.18,slate)
		for k in [-1.,1.]:
			var g=x+k*2.49
			limb(Vector3(g,14.+h,z),Vector3(g,22.+h,z),.82,.12,slate)



func citadel():
	for i in 46:
		var x=rng.randf_range(-37.,21.)
		var z=rng.randf_range(-139.,-100.)
		var h=56.-absf(x+9)*.38+rng.randf_range(-3.2,2.)
		var scarp=block(x,-39,z,rng.randf_range(4.,10.),h,rng.randf_range(5.,18.),slate)
		scarp.rotation.y=rng.randf_range(-.34,.34)
		scarp.rotation.z=rng.randf_range(-.125,.125)
	block(-9,10,-120,44,8,25,slate)
	for i in 31:
		var x=rng.randf_range(-28.,10.)
		var z=rng.randf_range(-133.,-111.)
		var w=rng.randf_range(2.8,6.)
		var h=rng.randf_range(6.,13.5)+11.*exp(-absf(x+8.)*.115)
		block(x,15,z,w,h,w,slate)
		block(x,14.65+h,z,w+.7,1.1,w+.7,slate)
		if i%3!=2:
			var peak := CylinderMesh.new()
			peak.radial_segments=7
			peak.bottom_radius=w*.76
			peak.top_radius=.03
			peak.height=rng.randf_range(5.,13.)
			mount(peak,slate,Vector3(x,15.65+h+peak.height*.5,z))
	for i in 9:
		var x=11.+i*7.5
		var z=-103.+i*1.75
		if i in [3,4]: continue
		block(x,-26,z,3.1,38,4.75,slate)
		block(x,10.75,z,8,2.1,5.15,slate).rotation.y=-.23

func grow():
	var blades:=SurfaceTool.new()
	blades.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 11:
		var base=Vector3(rng.randf_range(-.19,.19),0,rng.randf_range(-.19,.19))
		var h=rng.randf_range(.17,.58)
		for v in [base+Vector3(-.019,0,0),base+Vector3(.019,0,.024),base+Vector3(.08+rng.randf_range(-.14,.09),h,rng.randf_range(-.08,.08))]:
			blades.set_normal(Vector3.UP)
			blades.set_color(Color(.23,.207,.074) if v.y>.01 else Color(.039,.055,.021))
			blades.add_vertex(v)
	var grass=blades.commit()
	var grass_mat:=StandardMaterial3D.new()
	grass_mat.vertex_color_use_as_albedo=true
	grass_mat.cull_mode=BaseMaterial3D.CULL_DISABLED
	grass.surface_set_material(0,grass_mat)
	var patches:= MultiMesh.new()
	patches.transform_format = MultiMesh.TRANSFORM_3D
	patches.mesh = grass
	patches.instance_count=18000
	var count=0
	for i in patches.instance_count:
		var x=rng.randf_range(-26,26)
		var z=rng.randf_range(-32,34)
		if absf(x)<6.99 and absf(z)<13.5: continue
		if absf(x)<1.72+sin(z*.27) or (noise.get_noise_2d(x*1.9,z*1.9)<-.29 and rng.randf()<.88): continue
		var s=rng.randf_range(.48,1.78)
		patches.set_instance_transform(count,Transform3D(Basis(Vector3.UP,rng.randf_range(0,6.28)).scaled(Vector3.ONE*s),Vector3(x,terrain(x,z)-.056,z)))
		count+=1
	patches.visible_instance_count=count
	var inst := MultiMeshInstance3D.new()
	inst.multimesh=patches
	inst.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(inst)

func brazier(at):
	var fire := OmniLight3D.new()
	fire.light_color=Color(1.,.46,.116)
	fire.light_energy=3.1
	fire.omni_range=4.7
	add_child(fire)
	fire.position=at
	block(at.x,0,at.z,.38,at.y-.35,.38,slate)
	block(at.x,at.y-.47,at.z,.64,.14,.64,slate)
	var flame := StandardMaterial3D.new()
	flame.emission_enabled=true
	flame.emission=Color(1,.37,.026)
	flame.emission_energy_multiplier=5.
	var mesh=SphereMesh.new()
	mesh.rings=4
	mesh.radial_segments=5
	for i in 6:
		var glow=mount(mesh,flame,at+Vector3(rng.randf_range(-.15,.15),-.22,rng.randf_range(-.15,.15)))
		glow.scale=Vector3(.14,rng.randf_range(.09,.24),.14)
		glow.rotation.z=rng.randf_range(-.41,.41)






