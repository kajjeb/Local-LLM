extends Node2D
## Small test of the slime RPG on a phone: one map, Halon walking, one Giant Ant fight.
##
## The phone only draws. When it is linked to oldbeast, the dice come from the game's
## own rules (scripts/rpg_battle.py on the server). Without a link, or when oldbeast
## can't be reached, a small copy of the same level 1 fight runs on the phone.
## The pixel art is drawn by this script; the paintings in art/ are added at build time.

const TILE := 32                # one map tile on screen (16 px art, doubled)
const SPEED := 120.0            # walking speed, pixels per second
const LINK_FILE := "user://link.txt"

# T tree, . grass, , path, o pool, f flower
const MAP := [
	"TTTTTTTTTTTTTTTTTTTTTTTTTTTT",
	"TTTT....TTTTTTT...TTTTTTTTTT",
	"TT...f....TTTT......TTT...TT",
	"T.ooo......TT....f........TT",
	"T.ooooo..........,,,,,,....T",
	"T.oooo,,,,,.....,,....,,...T",
	"T..oo,,...,,...,,..TT..,,..T",
	"T....,.....,,,,,..TTTT..,,,T",
	"TT.f.......f.,,...TTTT...,,T",
	"TTT....TT.........fTT....f.T",
	"TTTT..TTTT......TT.....TTTTT",
	"TTTTTTTTTTTTTTTTTTTTTTTTTTTT",
]
const START := Vector2(7.5, 5.5)    # in tiles
const ANT := Vector2(23.5, 6.5)

var hero_pos := START * TILE
var facing := 1
var walk_time := 0.0
var mode := "map"               # map, battle
var ant_alive := true
var link := ""                  # the game link pasted by the player
var online := false             # is this fight run by oldbeast?
var local := {}                 # the phone's own copy of the fight
var busy := false
var last_status := ""           # how the fight on screen stands

var tiles := {}
var hero_frames: Array[Texture2D] = []
var ant_small: Texture2D
var painting: Texture2D

var world: Node2D
var hero: Sprite2D
var ant_marker: Sprite2D
var camera: Camera2D
var pad: Control
var battle: CanvasLayer
var menu_layer: CanvasLayer
var link_box: PanelContainer
var link_edit: LineEdit
var link_status: Label
var banner: Label

var held := {}                  # finger index -> direction from the d-pad
var ant_node: Control
var hero_node: TextureRect
var log_label: Label
var hero_label: Label
var enemy_label: Label
var hero_bar: ProgressBar
var enemy_bar: ProgressBar
var buttons := {}


func _ready() -> void:
	randomize()
	_make_art()
	if FileAccess.file_exists(LINK_FILE):
		link = FileAccess.get_file_as_string(LINK_FILE).strip_edges()
	_build_map()
	_build_map_ui()
	_say("Mossy Path. Something big is moving to the east.")


# ---------------------------------------------------------------- pixel art

func _img(rows: Array, colors: Dictionary) -> ImageTexture:
	var img := Image.create(rows[0].length(), rows.size(), false, Image.FORMAT_RGBA8)
	for y in rows.size():
		for x in rows[y].length():
			var c: String = rows[y][x]
			if colors.has(c):
				img.set_pixel(x, y, colors[c])
	return ImageTexture.create_from_image(img)


func _ground(base: Color, specks: Array, count: int, seed_value: int) -> Image:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var img := Image.create(16, 16, false, Image.FORMAT_RGBA8)
	img.fill(base)
	for i in count:
		img.set_pixel(rng.randi_range(0, 15), rng.randi_range(0, 15), specks[rng.randi() % specks.size()])
	return img


func _disc(img: Image, cx: float, cy: float, r: float, c: Color) -> void:
	for y in 16:
		for x in 16:
			if Vector2(x + 0.5 - cx, y + 0.5 - cy).length() <= r:
				img.set_pixel(x, y, c)


func _make_art() -> void:
	var grass := Color("3f7d3a")
	for v in 3:
		tiles["." + str(v)] = ImageTexture.create_from_image(
			_ground(grass, [Color("4c9144"), Color("356b32")], 26, 10 + v))
		tiles["," + str(v)] = ImageTexture.create_from_image(
			_ground(Color("a98a5c"), [Color("bfa172"), Color("8d7048"), Color("7a6a52")], 30, 20 + v))
		var pool := _ground(Color("2f6f9e"), [Color("3f86b8")], 14, 30 + v)
		for x in range(3 + v * 2, 8 + v * 2):
			pool.set_pixel(x, 5 + v * 3, Color("8cc7e8"))
		tiles["o" + str(v)] = ImageTexture.create_from_image(pool)
		var tree := _ground(Color("2c5a2a"), [Color("356b32")], 20, 40 + v)
		_disc(tree, 8, 13, 4, Color("17301a"))
		for y in range(10, 16):
			for x in range(7, 10):
				tree.set_pixel(x, y, Color("5a3d24"))
		_disc(tree, 8, 7, 7, Color("14361c"))
		_disc(tree, 7 + v % 2, 6, 5.5, Color("1f5228"))
		_disc(tree, 6, 4 + v % 2, 2.5, Color("33773a"))
		tiles["T" + str(v)] = ImageTexture.create_from_image(tree)
		var flower := _ground(grass, [Color("4c9144"), Color("356b32")], 26, 50 + v)
		for p in [Vector2i(4, 5), Vector2i(11, 10), Vector2i(8, 3)]:
			for d in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
				flower.set_pixel(p.x + d.x, p.y + d.y, Color("e8d3f0") if v != 1 else Color("9fe3ff"))
			flower.set_pixel(p.x, p.y, Color("f2c14e"))
		tiles["f" + str(v)] = ImageTexture.create_from_image(flower)
	var slime := {"o": Color("0b1e52"), "b": Color("2456d6"), "l": Color("5b93ff"),
		"w": Color("e8f4ff"), "e": Color("ff4d5e")}
	hero_frames = [
		_img([
			"................",
			"................",
			"................",
			"................",
			"......oooo......",
			"....oollllbo....",
			"...olwwllbbbo...",
			"..olwwlbbbbbbo..",
			"..ollbbbbbbbbo..",
			".olbbbebbbebbbo.",
			".olbbbebbbebbbo.",
			".obbbbbbbbbbbbo.",
			".obbbbbbbbbbbbo.",
			"..obbbbbbbbbbo..",
			"...oooooooooo...",
			"................"], slime),
		_img([
			"................",
			"................",
			"................",
			"................",
			"................",
			"................",
			".....oooooo.....",
			"...oollllbbboo..",
			"..olwwllbbbbbbo.",
			".olwwbbbbbbbbbbo",
			".olbbbebbbbebbbo",
			"obbbbbebbbbebbbo",
			"obbbbbbbbbbbbbbo",
			"obbbbbbbbbbbbbbo",
			".oooooooooooooo.",
			"................"], slime),
	]
	ant_small = _img([
		"................",
		"..a.........a...",
		"...a.......a....",
		"....a.....a.....",
		".....kkkkk......",
		"....kkrkrkk.....",
		"..a..kkkkk..a...",
		"...aa.kkk.aa....",
		".....kkkkk......",
		"..aaakkkkkaaa...",
		".a....kkk....a..",
		".....kkkkk......",
		"..a.kkhhkkk.a...",
		"...akkhkkkka....",
		"..a..kkkkk..a...",
		"................"], {"k": Color("2a1c18"), "h": Color("6b4a3a"), "r": Color("ffb03a"), "a": Color("1a1210")})
	if ResourceLoader.exists("res://art/giant-ant.webp"):
		painting = load("res://art/giant-ant.webp")


# ---------------------------------------------------------------- the map

func _sprite(tex: Texture2D, pos: Vector2, scale_by := 2.0) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = tex
	s.position = pos
	s.scale = Vector2(scale_by, scale_by)
	world.add_child(s)
	return s


func _build_map() -> void:
	world = Node2D.new()
	add_child(world)
	for y in MAP.size():
		for x in MAP[y].length():
			var key: String = MAP[y][x] + str((x * 7 + y * 13) % 3)
			_sprite(tiles[key], Vector2(x + 0.5, y + 0.5) * TILE)
	ant_marker = _sprite(ant_small, ANT * TILE, 3.0)
	hero = _sprite(hero_frames[0], hero_pos)
	camera = Camera2D.new()
	camera.limit_left = 0
	camera.limit_top = 0
	camera.limit_right = MAP[0].length() * TILE
	camera.limit_bottom = MAP.size() * TILE
	world.add_child(camera)
	camera.position = hero_pos
	camera.make_current()


func _walkable(p: Vector2) -> bool:
	for off in [Vector2(-9, 4), Vector2(9, 4), Vector2(-9, 13), Vector2(9, 13)]:
		var q: Vector2 = p + off
		var cell := Vector2i(int(q.x / TILE), int(q.y / TILE))
		if cell.y < 0 or cell.y >= MAP.size() or cell.x < 0 or cell.x >= MAP[0].length():
			return false
		if MAP[cell.y][cell.x] in ["T", "o"]:
			return false
	return true


func _direction() -> Vector2:
	var d := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	for v in held.values():
		d += v
	return d.limit_length(1.0)


func _process(delta: float) -> void:
	walk_time += delta
	ant_marker.position = ANT * TILE + Vector2(sin(walk_time * 1.7) * 10.0, sin(walk_time * 3.1) * 2.0)
	if mode != "map" or link_box.visible:
		return
	var d := _direction()
	if d.length() > 0.1:
		var step := d * SPEED * delta
		if _walkable(hero_pos + Vector2(step.x, 0)):
			hero_pos.x += step.x
		if _walkable(hero_pos + Vector2(0, step.y)):
			hero_pos.y += step.y
		if absf(d.x) > 0.2:
			facing = 1 if d.x > 0 else -1
		hero.texture = hero_frames[int(walk_time * 6.0) % 2]     # slimes hop and squash
	else:
		hero.texture = hero_frames[int(walk_time * 1.5) % 2]
	hero.position = hero_pos
	hero.flip_h = facing < 0
	camera.position = hero_pos
	if ant_alive and hero_pos.distance_to(ant_marker.position) < 30.0:
		_start_battle()


# ---------------------------------------------------------------- windows and buttons

func _window_style() -> StyleBoxFlat:
	var s := StyleBoxFlat.new()          # the blue menu window of the old console RPGs
	s.bg_color = Color(0.07, 0.10, 0.36, 0.94)
	s.border_color = Color("d8dcf5")
	s.set_border_width_all(2)
	s.set_corner_radius_all(6)
	s.set_content_margin_all(8)
	return s


func _panel() -> PanelContainer:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", _window_style())
	return p


func _label(text: String, size := 14) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	return l


func _button(text: String, action: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(110, 38)
	b.add_theme_font_size_override("font_size", 16)
	var normal := _window_style()
	var pressed := _window_style()
	pressed.bg_color = Color(0.25, 0.32, 0.75)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", normal)
	b.add_theme_stylebox_override("pressed", pressed)
	var off := _window_style()
	off.bg_color = Color(0.1, 0.1, 0.16, 0.9)
	off.border_color = Color("55586e")
	b.add_theme_stylebox_override("disabled", off)
	b.pressed.connect(action)
	return b


func _place(c: Control, preset: int, margin := 10) -> void:
	c.set_anchors_and_offsets_preset(preset, Control.PRESET_MODE_MINSIZE, margin)


func _build_map_ui() -> void:
	menu_layer = CanvasLayer.new()
	add_child(menu_layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	menu_layer.add_child(root)

	var top := _panel()
	root.add_child(top)
	banner = _label("", 14)
	top.add_child(banner)
	_place(top, Control.PRESET_TOP_LEFT)

	var link_button := _button("Link", _open_link)
	link_button.custom_minimum_size = Vector2(70, 32)
	root.add_child(link_button)
	_place(link_button, Control.PRESET_TOP_RIGHT)
	link_button.grow_horizontal = Control.GROW_DIRECTION_BEGIN

	pad = Control.new()                  # the d-pad, bottom left
	pad.custom_minimum_size = Vector2(130, 130)
	pad.size = Vector2(130, 130)
	pad.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pad.draw.connect(_draw_pad)
	root.add_child(pad)
	pad.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_KEEP_SIZE, 16)

	link_box = _panel()
	link_box.visible = false
	root.add_child(link_box)
	var v := VBoxContainer.new()
	v.custom_minimum_size = Vector2(460, 0)
	link_box.add_child(v)
	v.add_child(_label("Paste your game link (the one ending in ?key=...)", 14))
	link_edit = LineEdit.new()
	link_edit.placeholder_text = "http://your-server:8000/?key=..."
	link_edit.secret = true
	link_edit.custom_minimum_size = Vector2(0, 36)
	v.add_child(link_edit)
	link_status = _label("Empty = fights run on the phone.", 12)
	link_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	link_status.custom_minimum_size = Vector2(460, 0)
	v.add_child(link_status)
	var row := HBoxContainer.new()
	v.add_child(row)
	row.add_child(_button("Save", _save_link))
	row.add_child(_button("Close", func(): link_box.visible = false))


func _open_link() -> void:
	held.clear()
	link_edit.text = link
	link_box.visible = true
	link_box.reset_size()
	_place(link_box, Control.PRESET_CENTER_TOP, 20)   # top half: the keyboard covers the bottom
	link_box.grow_horizontal = Control.GROW_DIRECTION_BOTH


func _save_link() -> void:
	link = link_edit.text.strip_edges()
	var f := FileAccess.open(LINK_FILE, FileAccess.WRITE)
	f.store_string(link)
	f.close()
	if link == "":
		link_status.text = "Saved. Fights run on the phone."
		return
	link_status.text = "Trying..."
	var r = await _ask("start")
	link_status.text = "Connected: oldbeast will run the fights." if r is Dictionary else str(r)


func _say(text: String) -> void:
	banner.text = text


func _draw_pad() -> void:
	var c := Vector2(65, 65)
	pad.draw_circle(c, 64, Color(0, 0, 0, 0.28))
	for d in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		var side: Vector2 = d.orthogonal() * 16.0
		pad.draw_colored_polygon(PackedVector2Array([c + d * 56, c + d * 28 + side, c + d * 28 - side]),
			Color(1, 1, 1, 0.75))


func _pad_direction(pos: Vector2) -> Vector2:
	var v := pos - (pad.global_position + Vector2(65, 65))
	if v.length() < 10:
		return Vector2.ZERO
	return Vector2.from_angle(snappedf(v.angle(), PI / 4))     # 8 directions


func _input(event: InputEvent) -> void:
	if mode != "map" or link_box.visible:
		held.clear()
		return
	if event is InputEventScreenTouch:
		var near: bool = event.position.distance_to(pad.global_position + Vector2(65, 65)) < 90
		if event.pressed and near:
			held[event.index] = _pad_direction(event.position)
		elif not event.pressed:
			held.erase(event.index)
	elif event is InputEventScreenDrag and held.has(event.index):
		held[event.index] = _pad_direction(event.position)


# ---------------------------------------------------------------- the fight

func _start_battle() -> void:
	mode = "battle"
	held.clear()
	menu_layer.visible = false
	last_status = ""
	_build_battle()
	_set_buttons(false, false, false)
	log_label.text = "A Giant Ant blocks the path!"
	var flash := ColorRect.new()                 # the screen flashes into the fight
	flash.color = Color(1, 1, 1, 0)
	flash.set_anchors_preset(Control.PRESET_FULL_RECT)
	flash.mouse_filter = Control.MOUSE_FILTER_IGNORE     # it lies over the buttons: let taps through
	battle.add_child(flash)
	var t := create_tween()
	for i in 2:
		t.tween_property(flash, "color:a", 1.0, 0.08)
		t.tween_property(flash, "color:a", 0.0, 0.08)
	t.tween_callback(flash.queue_free)
	var r = await _ask("start") if link != "" else null
	online = r is Dictionary
	if not online:
		local = {"hp": 10, "ant": 5, "absorbed": false}
		r = _local("start")
		if link != "":
			r["lines"].append("(oldbeast not reached: fighting on the phone)")
	else:
		r["lines"].append("(rules: oldbeast)")
	_show(r)


func _bar(color: Color) -> ProgressBar:
	var b := ProgressBar.new()
	b.show_percentage = false
	b.custom_minimum_size = Vector2(150, 8)
	var fill := StyleBoxFlat.new()
	fill.bg_color = color
	var back := StyleBoxFlat.new()
	back.bg_color = Color(0, 0, 0, 0.6)
	b.add_theme_stylebox_override("fill", fill)
	b.add_theme_stylebox_override("background", back)
	return b


func _build_battle() -> void:
	battle = CanvasLayer.new()
	battle.layer = 2
	add_child(battle)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	battle.add_child(root)
	var back := ColorRect.new()
	back.color = Color("0d1a12")
	back.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(back)

	var columns := HBoxContainer.new()
	columns.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 8)
	columns.add_theme_constant_override("separation", 8)
	root.add_child(columns)

	var picture := Control.new()                 # left: the painting of the ant, Halon in front
	picture.custom_minimum_size = Vector2(240, 0)
	picture.clip_contents = true
	columns.add_child(picture)
	if painting:
		var art := TextureRect.new()
		art.texture = painting
		art.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		art.set_anchors_preset(Control.PRESET_FULL_RECT)
		picture.add_child(art)
		ant_node = art
	else:
		var art := TextureRect.new()
		art.texture = ant_small
		art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		art.set_anchors_preset(Control.PRESET_FULL_RECT)
		picture.add_child(art)
		ant_node = art
	hero_node = TextureRect.new()
	hero_node.texture = hero_frames[0]
	hero_node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	hero_node.size = Vector2(96, 96)
	picture.add_child(hero_node)
	hero_node.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_KEEP_SIZE, 0)

	var right := VBoxContainer.new()
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.add_theme_constant_override("separation", 6)
	columns.add_child(right)

	var stats := _panel()
	right.add_child(stats)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 16)
	stats.add_child(grid)
	enemy_label = _label("Giant Ant", 15)
	enemy_bar = _bar(Color("e0843a"))
	enemy_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	hero_label = _label("Halon", 15)
	hero_bar = _bar(Color("4fc96a"))
	hero_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	for n in [enemy_label, enemy_bar, hero_label, hero_bar]:
		grid.add_child(n)

	var text := _panel()
	text.size_flags_vertical = Control.SIZE_EXPAND_FILL
	right.add_child(text)
	log_label = _label("", 13)
	log_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	text.add_child(log_label)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	right.add_child(row)
	buttons = {
		"attack": _button("Attack", _act.bind("attack")),
		"absorb": _button("Absorb", _act.bind("absorb")),
		"leave": _button("Run", _leave),
	}
	for b in buttons.values():
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(b)


func _set_buttons(attack: bool, absorb: bool, leave: bool) -> void:
	buttons["attack"].disabled = not attack
	buttons["absorb"].disabled = not absorb
	buttons["leave"].disabled = not leave


func _act(what: String) -> void:
	if busy:
		return
	busy = true
	_set_buttons(false, false, false)
	var r
	if online:
		r = await _ask(what)
		if not r is Dictionary:
			log_label.text = str(r) + "\nPress again, or Run."
			_set_buttons(true, what == "absorb", true)
			busy = false
			return
	else:
		r = _local(what)
	_show(r)
	busy = false


func _show(r: Dictionary) -> void:
	var hp := int(r["hero"]["hp"])
	var foe := int(r["enemy"]["hp"])
	hero_label.text = "Halon  HP %d/%d" % [hp, int(r["hero"]["max_hp"])]
	enemy_label.text = "Giant Ant  HP %d/%d" % [foe, int(r["enemy"]["max_hp"])]
	hero_bar.max_value = r["hero"]["max_hp"]
	enemy_bar.max_value = r["enemy"]["max_hp"]
	var hurt := hp < hero_bar.value and hero_bar.value <= hero_bar.max_value and log_label.text != ""
	var struck := foe < enemy_bar.value
	hero_bar.value = hp
	enemy_bar.value = foe
	log_label.text = "\n".join(PackedStringArray(r["lines"]))
	var status: String = r["status"]
	last_status = status
	if status == "won" or status == "absorbed":     # dim first: a blink puts back the colour it found
		ant_node.modulate = Color(0.45, 0.45, 0.5)
	if status == "lost":
		hero_node.modulate = Color(1, 1, 1, 0.25)
	if struck:
		_blink(ant_node)
	if hurt:
		_blink(hero_node)
	_set_buttons(status == "fight", status == "won", true)
	buttons["leave"].text = "Run" if status == "fight" else "Back to map"


func _blink(node: CanvasItem) -> void:
	var base := node.modulate
	var t := create_tween()
	for i in 2:
		t.tween_property(node, "modulate", Color(3, 0.6, 0.6), 0.07)
		t.tween_property(node, "modulate", base, 0.07)


func _leave() -> void:
	var lost := last_status == "lost"
	var won := last_status == "won" or last_status == "absorbed"
	battle.queue_free()
	menu_layer.visible = true
	mode = "map"
	busy = false
	if not won:
		hero_pos = START * TILE
	hero.position = hero_pos
	camera.position = hero_pos
	if won:
		ant_alive = false
		ant_marker.visible = false
		_say("The path is clear. A new ant will come in a moment.")
		get_tree().create_timer(12.0).timeout.connect(_respawn)
	elif lost:
		_say("Halon reformed at the Spawn Pool.")
	else:
		_say("Halon slipped away to the Spawn Pool.")


func _respawn() -> void:
	ant_alive = true
	ant_marker.visible = true
	_say("Another Giant Ant is marching on the path.")


# ---------------------------------------------------------------- the two sets of dice

## Ask oldbeast. Returns a Dictionary, or a String saying what went wrong.
func _ask(what: String):
	var parts := RegEx.create_from_string("^(http://[^/?]+)/?(?:\\?key=([A-Za-z0-9_-]+))?$").search(link)
	if parts == null:
		return "That doesn't look like a game link (http://...:8000/?key=...)."
	var headers := ["Content-Type: application/json"]
	if parts.get_string(2) != "":
		headers.append("Cookie: rpg_key=" + parts.get_string(2))
	var http := HTTPRequest.new()
	http.timeout = 6.0
	add_child(http)
	var err := http.request(parts.get_string(1) + "/api/battle", headers, HTTPClient.METHOD_POST,
		JSON.stringify({"do": what}))
	if err != OK:
		http.queue_free()
		return "Can't reach oldbeast."
	var res: Array = await http.request_completed
	http.queue_free()
	if res[0] != HTTPRequest.RESULT_SUCCESS:
		return "Can't reach oldbeast. Is Tailscale on?"
	if res[1] == 403:
		return "oldbeast says Locked: the key in the link is wrong or missing."
	if res[1] == 404:
		return "oldbeast answered, but its game doesn't have the phone fight yet."
	var data = JSON.parse_string(res[3].get_string_from_utf8())
	if res[1] != 200 or not data is Dictionary or not data.has("status"):
		return "oldbeast sent an answer the app doesn't understand."
	return data


func _d(sides: int) -> int:
	return randi_range(1, sides)


## The same level 1 fight as scripts/rpg_battle.py, on the phone's own dice.
func _local(what: String) -> Dictionary:
	var lines: Array = []
	var lost := false
	if what == "start":
		lines.append("A Giant Ant blocks the path!")
	elif what == "attack":
		var d := _d(20)
		lines.append("Halon slams: d20=%d +1 = %d vs AC 12" % [d, d + 1])
		if d != 1 and (d == 20 or d + 1 >= 12):
			var dmg := maxi(1, _d(6) + 1)
			if d == 20 and _d(20) + 1 >= 12:
				dmg *= 2
			local["ant"] = maxi(0, local["ant"] - dmg)
			lines.append("Hit for %d damage." % dmg)
		else:
			lines.append("Halon misses.")
		if local["ant"] == 0:
			lines.append("The Giant Ant is down! +100 XP.")
		else:
			var e := _d(20)
			lines.append("The ant bites: d20=%d +1 = %d vs your AC 12" % [e, e + 1])
			if e != 1 and (e == 20 or e + 1 >= 12):
				var bite := _d(4)
				if e == 20 and _d(20) + 1 >= 12:
					bite *= 2
				local["hp"] = maxi(0, local["hp"] - bite)
				lines.append("Halon takes %d damage." % bite)
			else:
				lines.append("The ant misses.")
			if local["hp"] == 0:
				lost = true
				lines.append("Halon dissolves... and will reform at the Spawn Pool.")
	elif what == "absorb":
		local["absorbed"] = true
		lines = ["Absorbed the Giant Ant: +4 Bio-Mass.", "New trait: Ant Grip (Climb +2)",
			"New evolution: Reinforced Exoskeleton (rank 1, free): Natural armor +1. From ants."]
	var status := "fight"
	if local["absorbed"]:
		status = "absorbed"
	elif local["ant"] == 0:
		status = "won"
	if lost:
		status = "lost"
	return {"status": status, "lines": lines, "hero": {"hp": local["hp"], "max_hp": 10},
		"enemy": {"hp": local["ant"], "max_hp": 5}}
