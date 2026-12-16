extends Node3D
const ASSETS := "res://assets/kiln/models/"
const VIEWS := [
	[Vector3(68, 6.8, 89), Vector3(63, 3.8, 62)],
	[Vector3(-25, 5.6, 18), Vector3(19, 2.1, -7)],
	[Vector3(122, 106, 165), Vector3(63, 3, 63)],
	[Vector3(144, 177, 198), Vector3(-4, 3, 0)]
]
var cached: Array[Resource] = []
var cam := Camera3D.new()
var pine_pass := Node3D.new()
var valley := Node3D.new()
var caption := Label.new()
var view := 0
var env: Environment

# Support a fresh source checkout, even when no .godot import cache exists.
func warm_asset(path: String) -> void:
	if ResourceLoader.has_cached(path): return
	var res: Resource
	if path.ends_with(".glb"):
		var doc := GLTFDocument.new()
		var state := GLTFState.new()
		var bytes := FileAccess.get_file_as_bytes(path)
		if doc.append_from_buffer(bytes, path.get_base_dir() + "/", state) != OK:
			push_error("GLB import failed " + path)
			return
		var root := doc.generate_scene(state)
		var packed := PackedScene.new()
		packed.pack(root)
		root.free()
		res = packed
	elif path.ends_with(".png"):
		var image := Image.new()
		image.load_png_from_buffer(FileAccess.get_file_as_bytes(path))
		res = ImageTexture.create_from_image(image)
	if res:
		res.take_over_path(path)
		cached.append(res)

func _ready() -> void:
	for file in DirAccess.get_files_at(ASSETS):
		warm_asset(ASSETS + file)
	warm_asset("res://pines.glb")
	add_child(pine_pass)
	add_child(valley)
	pine_pass.add_child(load("res://pines.glb").instantiate())
	valley.add_child(load(ASSETS+"valley.tscn").instantiate())
	for chunk in valley.find_children('*', 'MeshInstance3D', true, false):
		chunk.visibility_range_begin_margin = 0.0
		chunk.visibility_range_end_margin = 0.0
	valley.add_child(load(ASSETS+"meadow.tscn").instantiate())
	var look: Node = load("res://assets/kiln/looks/soft_toy.tscn").instantiate()
	add_child(look)
	env = look.get_node("WorldEnvironment").environment
	env.fog_enabled = true
	env.ambient_light_energy = 0.72
	env.sky.sky_material.ground_bottom_color = Color('344650')
	env.sky.sky_material.ground_horizon_color = Color('a7c7db')
	env.fog_light_color = Color("b3cfe2")
	env.fog_sky_affect = 0.14
	look.get_node("Sun").directional_shadow_max_distance = 130.0
	add_child(cam)
	cam.current = true
	add_child(caption)
	caption.position = Vector2(22,20)
	caption.add_theme_font_size_override("font_size",17)
	caption.add_theme_constant_override("outline_size",6)
	caption.add_theme_color_override("font_outline_color",Color(0.06,0.10,0.12,0.85))
	go_to(0)
	print("PREVIEW READY | TopoTopo + KILN")

func go_to(index: int) -> void:
	view = index
	pine_pass.visible = view % 2 == 0
	valley.visible = not pine_pass.visible
	env.fog_density = 0.0019 if view < 2 else 0.00012
	cam.fov = 55 if view < 2 else 61
	cam.position = VIEWS[view][0]
	cam.look_at(VIEWS[view][1])
	var title := "TopoTopo  /  Pine pass" if pine_pass.visible else "KILN  /  Valley"
	caption.text = title + "     |     1–2  Ground     3–4  Overview     RMB + WASD / QE  Fly     H  Hide"

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode >= KEY_1 and event.keycode <= KEY_4:
			go_to(event.keycode - KEY_1)
		elif event.keycode == KEY_H: caption.visible = not caption.visible
		elif event.keycode == KEY_ESCAPE: Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if event.pressed else Input.MOUSE_MODE_VISIBLE
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		cam.rotation.y -= event.relative.x * 0.003
		cam.rotation.x = clampf(cam.rotation.x - event.relative.y * 0.003,-1.54,1.54)

func _process(dt: float) -> void:
	var dir := Vector3(
		float(Input.is_key_pressed(KEY_D)) - float(Input.is_key_pressed(KEY_A)),
		float(Input.is_key_pressed(KEY_E)) - float(Input.is_key_pressed(KEY_Q)),
		float(Input.is_key_pressed(KEY_S)) - float(Input.is_key_pressed(KEY_W)))
	cam.position += cam.basis * dir.normalized() * dt * (38 if Input.is_key_pressed(KEY_SHIFT) else 10)



