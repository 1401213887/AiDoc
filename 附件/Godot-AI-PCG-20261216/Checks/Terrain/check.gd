extends SceneTree

func _initialize() -> void:
	call_deferred("run")

func run() -> void:
	var spec = JSON.parse_string(FileAccess.get_file_as_string("res://data/main.json"))
	var info = JSON.parse_string(FileAccess.get_file_as_string("res://data/land.json"))
	var bytes := FileAccess.get_file_as_bytes("res://data/land.r16")
	var img := Image.create(128, 128, false, Image.FORMAT_RF)
	for z in 128:
		for x in 128:
			var h: float = info.height_min + (info.height_max - info.height_min) * bytes.decode_u16((z * 128 + x) * 2) / 65535.0
			img.set_pixel(x, z, Color(h, 0, 0))
	var camera := Camera3D.new()
	root.add_child(camera)
	camera.position = Vector3(64,40,94)
	camera.look_at(Vector3(64,0,64))
	camera.current = true
	var t := Terrain3D.new()
	t.free_editor_textures = false
	root.add_child(t)
	t.region_size = Terrain3D.SIZE_128
	t.material.world_background = Terrain3DMaterial.NONE
	t.data.import_images([img, null, null], Vector3.ZERO, 0.0, 1.0)
	var bad := 0
	var err_max := 0.0
	for z in 128:
		for x in 128:
			var h: float = t.data.get_height(Vector3(x,0,z))
			if not is_finite(h):
				bad += 1
			else:
				err_max = maxf(err_max, absf(h - img.get_pixel(x,z).r))
	print("TERRAIN regions=",t.data.get_region_count()," invalid_samples=",bad," max_error_m=",err_max)
	var ext := preload("res://addons/topotopo/gltf_instancing.gd").new()
	GLTFDocument.register_gltf_document_extension(ext)
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var glb := FileAccess.get_file_as_bytes("res://data/pines.glb")
	var result := doc.append_from_buffer(glb, "res://data/", state)
	if result != OK:
		print("GLB error ",result)
		quit(1)
		return
	var scene := doc.generate_scene(state)
	root.add_child(scene)
	var points: Array[Transform3D] = []
	for n in scene.find_children("*", "", true, false):
		print(n.name, " ", n.get_class()," meta=",n.get_meta_list())
		if not n.has_meta("topotopo_instances"): continue
		var rows: PackedFloat32Array = n.get_meta("topotopo_instances")
		for j in range(0,rows.size(),12):
			var p: Vector3 = n.global_transform * Vector3(rows[j+3],rows[j+7],rows[j+11])
			var b := Basis(Vector3(rows[j],rows[j+4],rows[j+8]),Vector3(rows[j+1],rows[j+5],rows[j+9]),Vector3(rows[j+2],rows[j+6],rows[j+10]))
			points.append(Transform3D(b,p))
	var road: Array = spec.nodes.route.params.points
	var dmin := INF
	var hmax := 0.0
	var surf: Array[float] = []
	var corrected: Array[Transform3D] = []
	var delta: Array[float] = []
	var outside := 0
	var blocked := 0
	var nearest := INF
	for i in points.size():
		var p := points[i].origin
		var h: float = t.data.get_height(p)
		if not is_finite(h):
			outside += 1
		else:
			hmax = maxf(hmax,absf(h-p.y))
			delta.append(absf(h-p.y))
			var surface := t.data.get_surface_height(p)
			if is_finite(surface):
				surf.append(absf(surface-p.y))
				corrected.append(Transform3D(points[i].basis, Vector3(p.x, surface, p.z)))
			else:
				outside += 1
		var q := Vector2(p.x,p.z)
		var d := INF
		for k in range(1,road.size()):
			var a := Vector2(road[k-1][0],road[k-1][2])
			var b := Vector2(road[k][0],road[k][2])
			d = minf(d,q.distance_to(Geometry2D.get_closest_point_to_segment(q,a,b)))
		dmin = minf(d,dmin)
		if d < spec.vars.road_width * 0.5: blocked += 1
		for j in i:
			nearest = minf(nearest, q.distance_to(Vector2(points[j].origin.x,points[j].origin.z)))
	print("FOREST trees=",points.size()," min_axis_distance_m=",dmin," blocked_centres=",blocked," min_pair_m=",nearest," max_ground_error_m=",hmax," invalid_heights=",outside)
	delta.sort()
	print('P50=',delta[delta.size()/2],' p95=',delta[ceil(delta.size()*0.95)-1])
	surf.sort()
	print("SURFACE valid=",surf.size()," p95=",surf[ceil(surf.size()*0.95)-1]," max=",surf.back())
	var src := MeshInstance3D.new()
	src.mesh = scene.find_child("source_0",true,false).mesh
	var pine := PackedScene.new()
	pine.pack(src)
	src.free()
	var ma := Terrain3DMeshAsset.new()
	ma.scene_file = pine
	ma.height_offset = 0.0
	t.assets.set_mesh_asset(0,ma)
	t.instancer.add_transforms(0,corrected)
	if DisplayServer.get_name() != 'headless':
		for frame in 3:
			await RenderingServer.frame_post_draw
	var data = t.data.get_region(Vector2i.ZERO).instances
	var stored := 0
	if data.has(0):
		for cell in data[0].values():
			stored += cell[0].size()
	print("STORED count=",stored," asset_count=",ma.get_instance_count())
	var packed := PackedScene.new()
	print("PACK result=",packed.pack(scene))
	GLTFDocument.unregister_gltf_document_extension(ext)
	scene.free()
	t.free()
	quit(0 if points.size()==360 and blocked+bad+outside==0 and stored==360 else 2)






