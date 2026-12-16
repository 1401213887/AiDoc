extends SceneTree

func _initialize() -> void:
	call_deferred("run")

func run() -> void:
	var ext := preload("res://addons/topotopo/gltf_instancing.gd").new()
	GLTFDocument.register_gltf_document_extension(ext)
	# The runtime already registers the ImporterMesh conversion extension.
	
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var glb := FileAccess.get_file_as_bytes("res://pines/outputs/pines/pines.glb")
	var result := doc.append_from_buffer(glb, "res://pines/outputs/pines/", state)
	if result != OK:
		print("GLB error ",result)
		quit(1)
		return
	var scene := doc.generate_scene(state)
	root.add_child(scene)
	var post = preload("res://addons/topotopo/instances_check.gd").new()
	post._post_process(scene)
	var mmis := scene.find_children("*","MultiMeshInstance3D",true,false)
	print("POST_PLUGIN mmi=",mmis.size()," instances=",mmis[0].multimesh.instance_count)
	var packed := PackedScene.new()
	print("PACK status=",packed.pack(scene))
	var baked := packed.instantiate()
	var counts := baked.find_children("*","MultiMeshInstance3D",true,false)
	print("REOPEN multi=",counts.size()," instance_count=",counts[0].multimesh.instance_count," static_meshes=",baked.find_children("*","MeshInstance3D",true,false).size())
	baked.free()
	
	GLTFDocument.unregister_gltf_document_extension(ext)
	var passed = counts.size() == 1 and mmis[0].multimesh.instance_count == 360
	scene.free()
	quit(0 if passed else 2)

