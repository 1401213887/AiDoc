extends SceneTree
const FOLDER := "res://assets/kiln/models/"
var held: Array[Resource] = []

func _initialize() -> void:
	call_deferred("run")

func run() -> void:
	for file in DirAccess.get_files_at(FOLDER):
		var path: String = FOLDER + file
		if file.ends_with(".glb"):
			var doc := GLTFDocument.new()
			var state := GLTFState.new()
			if doc.append_from_buffer(FileAccess.get_file_as_bytes(path), FOLDER, state) != OK:
				print("FAILED ",file)
				quit(1)
				return
			var model := doc.generate_scene(state)
			var packed := PackedScene.new()
			packed.pack(model)
			model.free()
			packed.take_over_path(path)
			held.append(packed)
		elif file.ends_with(".png"):
			var img := Image.new()
			img.load_png_from_buffer(FileAccess.get_file_as_bytes(path))
			var tex := ImageTexture.create_from_image(img)
			tex.take_over_path(path)
			held.append(tex)
	var valley = load(FOLDER+"valley.tscn").instantiate()
	root.add_child(valley)
	var meadow = load(FOLDER+"meadow.tscn").instantiate()
	root.add_child(meadow)
	await physics_frame
	await physics_frame
	var ground = valley.get_node("Collision/Shape").shape
	print("VALLEY heightmap=",ground.map_width,"x",ground.map_depth," meshes=",valley.find_children("*","MeshInstance3D",true,false).size()," lods=",valley.lod_ranges)
	var n := 0
	var chunks := 0
	var missing := 0
	for m in meadow.find_children("*","MultiMeshInstance3D",true,false):
		if m.has_meta("kiln_lod"): continue
		n += m.multimesh.instance_count
		chunks += 1
		if not m.multimesh.mesh: missing += 1
	print("MEADOW base_chunks=",chunks," instances=",n," missing_mesh=",missing)
	var hit_count := 0
	for x in [-96,-48,0,48,96]:
		for z in [-96,-48,0,48,96]:
			var query := PhysicsRayQueryParameters3D.create(Vector3(x,80,z), Vector3(x,-40,z))
			var hit = root.world_3d.direct_space_state.intersect_ray(query)
			if hit.get("collider") == valley.get_node("Collision"):
				hit_count += 1
	print("RAYS terrain_hits=",hit_count,"/25")
	valley.free()
	meadow.free()
	quit(0 if hit_count==25 and missing==0 and n>0 else 2)
