extends SceneTree
func _initialize():
	check.call_deferred()
func check():
	var demo=load("res://close.tscn").instantiate()
	root.add_child(demo)
	await physics_frame
	await physics_frame
	for i in 3:
		demo.set_mesh(i)
		var holder=[demo.high,demo.mid,demo.mass][i]
		var tris=0
		for m in holder.get_child(0).find_children("*","MeshInstance3D",true,false):
			tris+=m.mesh.get_faces().size()/3
		print("LOD ",i," bays=",holder.get_child_count()," tris/bay=",tris," total=",tris*holder.get_child_count())
	for x in [0.,1.46,2.54]:
		demo.walker.position=Vector3(x,.002,4.0)
		var hit=demo.walker.move_and_collide(Vector3(0,0,-8))
		print("Capsule x=",x," hit=",hit!=null," end=",demo.walker.position)
		assert((hit!=null)==(x>2.))
	for k in [KEY_M,KEY_C,KEY_B,KEY_F]:
		var e:=InputEventKey.new()
		e.keycode=k
		e.pressed=true
		demo._input(e)
	await physics_frame
	await physics_frame
	print("Walk=",demo.walking," height=",demo.camera.position.y," clay=",demo.clay," base=",demo.mass.visible)
	quit()

