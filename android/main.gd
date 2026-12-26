extends Node2D
## The slime RPG on a phone: walk the world, fight, absorb.
##
## The phone only draws. Linked to the server, it shows your real game: the places,
## creatures, dice and save all belong to scripts/rpg_phone.py there. Without a link,
## or when the server can't be reached, a one-map practice fight runs on the phone.
## The pixel art is drawn by this script; the paintings in art/ are added at build time.

const Sheet := preload("res://sheet.gd")
const TILE := 32                # one map tile on screen (16 px art, doubled)
const SPEED := 120.0            # walking speed, pixels per second
const LINK_FILE := "user://link.txt"
const GAME_FILE := "user://game.txt"    # which saved game this phone plays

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
const START := Vector2(7.5, 5.5)    # practice map, in tiles
const ANT := Vector2(23.5, 6.5)
const W := 26                       # a real place, in tiles
const H := 13
const CENTER := Vector2i(12, 6)
# where the exits of a place can be, per side: the first tile of a two-tile gap
const GAPS := {
	"left": [Vector2i(0, 5), Vector2i(0, 2)], "right": [Vector2i(25, 5), Vector2i(25, 2)],
	"top": [Vector2i(16, 0), Vector2i(9, 0)], "bottom": [Vector2i(12, 12), Vector2i(19, 12)]}
const SPOTS := [Vector2i(19, 4), Vector2i(19, 9), Vector2i(7, 3), Vector2i(7, 9), Vector2i(16, 10),
	Vector2i(12, 2), Vector2i(22, 7), Vector2i(3, 7), Vector2i(15, 2), Vector2i(22, 10)]
const ALIASES := {"goblin-tracker": "goblin-scout", "sovereign-of-the-corrupted-web": "corrupted-web-sovereign"}

var hero_pos := START * TILE
var facing := 1
var walk_time := 0.0
var mode := "map"               # map, battle
var ant_alive := true
var link := ""                  # the game link pasted by the player
var game_id := "main"
var game_name := ""
var real := false               # playing your save on the server, or practising on the phone?
var data := {}                  # the last thing the server told us
var grid: Array = []            # the map on screen
var place_id := ""
var foes: Array = []            # creatures on the map: {id, name, node, alive}
var gaps: Array = []            # exits on the map: {id, cells}
var foe_id := ""                # the creature on the fight screen
var skip_foe := ""              # just left it: don't walk straight back into the fight
var local := {}                 # the phone's own copy of the fight
var busy := false
var last_status := ""           # how the fight on screen stands

var tiles := {}
var hero_frames: Array[Texture2D] = []
var ant_small: Texture2D
var painting: Texture2D
var beast_small: Texture2D
var rest_button: Button
var games_button: Button
var sheet_button: Button
var sheet_screen: CanvasLayer
var games_box: PanelContainer
var games_list: VBoxContainer
var games_status: Label
var name_edit: LineEdit
var pick_button: Button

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
var log_label: RichTextLabel
var picture: Control
var back: ColorRect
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
	if FileAccess.file_exists(GAME_FILE):
		game_id = FileAccess.get_file_as_string(GAME_FILE).strip_edges()
	_build_map_ui()
	sheet_screen = Sheet.new(self)
	add_child(sheet_screen)
	_show_practice("Mossy Path (practice). Something big is moving to the east.")
	if link != "":
		_open_games()                  # which game? asked every time the app starts


func _notification(what: int) -> void:
	# back from another app: the browser game may have moved Halon
	if what == NOTIFICATION_APPLICATION_RESUMED and real and mode == "map" and not busy and not games_box.visible and not sheet_screen.visible:
		_connect_server()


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
	beast_small = _img([
		"................",
		"................",
		"..k..........k..",
		"..kk........kk..",
		"..kkk......kkk..",
		"..kkkkkkkkkkkk..",
		".kkkkkkkkkkkkkk.",
		".kkrrkkkkkkrrkk.",
		".kkrrkkkkkkrrkk.",
		".kkkkkkkkkkkkkk.",
		"..kkkwkwwkwkkk..",
		"...kkkkkkkkkk...",
		"....kkk..kkk....",
		"....kk....kk....",
		"................",
		"................"], {"k": Color("3b2b4a"), "r": Color("ffb03a"), "w": Color("e8e0d0")})
	painting = _art_for("Giant Ant")


func _art_for(creature: String) -> Texture2D:
	var slug := creature.to_lower().replace(" ", "-")
	for name in [slug, ALIASES.get(slug, slug), slug.trim_prefix("elite-")]:
		if ResourceLoader.exists("res://art/%s.webp" % name):
			return load("res://art/%s.webp" % name)
	return null


# ---------------------------------------------------------------- the map

func _clear_world() -> void:
	if world:
		world.queue_free()
	world = Node2D.new()
	add_child(world)
	move_child(world, 0)
	foes = []
	gaps = []
	ant_marker = null


func _draw_grid() -> void:
	for y in grid.size():
		for x in grid[y].length():
			var key: String = grid[y][x] + str((x * 7 + y * 13) % 3)
			_sprite(tiles[key], Vector2(x + 0.5, y + 0.5) * TILE)


func _add_hero(at: Vector2) -> void:
	hero_pos = at
	hero = _sprite(hero_frames[0], hero_pos)
	camera = Camera2D.new()
	camera.limit_left = 0
	camera.limit_top = 0
	camera.limit_right = grid[0].length() * TILE
	camera.limit_bottom = grid.size() * TILE
	world.add_child(camera)
	camera.position = hero_pos
	camera.make_current()


func _show_practice(message: String) -> void:
	real = false
	place_id = ""
	games_button.visible = false
	sheet_button.visible = false
	_clear_world()
	grid = MAP
	_draw_grid()
	ant_marker = _sprite(ant_small, ANT * TILE, 3.0)
	ant_marker.visible = ant_alive
	_add_hero(START * TILE)
	rest_button.visible = false
	pick_button.visible = false
	_say(message)


func _connect_server() -> void:
	busy = true
	var r = await _ask("look")
	busy = false
	if r is Dictionary:
		_show_place(r, "")
	else:
		if real:
			_say(str(r))
		else:
			_say(str(r) + "\nPractice map for now.")


func _set_cell(rows: Array, c: Vector2i, kind: String) -> void:
	if c.x >= 0 and c.y >= 0 and c.x < W and c.y < H:
		rows[c.y][c.x] = kind


func _path(rows: Array, from: Vector2i, to: Vector2i) -> void:
	# two tiles wide: along the row first, then along the column
	var p := from
	while true:
		for off in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(0, 1), Vector2i(1, 1)]:
			var c: Vector2i = p + off
			if c.x > 0 and c.y > 0 and c.x < W - 1 and c.y < H - 1:
				_set_cell(rows, c, ",")
		if p.x != to.x:
			p.x += signi(to.x - p.x)
		elif p.y != to.y:
			p.y += signi(to.y - p.y)
		else:
			break


func _side(dx: int, dy: int) -> Array:
	var order := []
	if absi(dx) >= absi(dy):
		order = ["right" if dx > 0 else "left", "bottom" if dy > 0 else "top"]
	else:
		order = ["bottom" if dy > 0 else "top", "right" if dx > 0 else "left"]
	for s in ["right", "left", "top", "bottom"]:
		if not s in order:
			order.append(s)
	return order


## Draw a place from what the server says is there. The same place always looks the same.
func _show_place(r: Dictionary, came_from: String) -> void:
	data = r
	real = true
	var id: String = r["place"]["id"]
	var keep := id == place_id                  # same place again: Halon stays where he stands
	var stood := hero_pos
	place_id = id
	_clear_world()

	var rng := RandomNumberGenerator.new()
	rng.seed = hash(id)
	var rows := []
	for y in H:
		var row := []
		for x in W:
			var border := x == 0 or y == 0 or x == W - 1 or y == H - 1
			var roll := rng.randf()
			row.append("T" if border or roll < 0.14 else ("f" if roll > 0.96 else "."))
		rows.append(row)
	if r["place"]["safe"]:
		for y in range(2, 5):
			for x in range(3, 8):
				if Vector2(x - 5, (y - 3) * 2.0).length() < 2.8:
					rows[y][x] = "o"

	var taken := {}
	var exit_list := []
	var entry := Vector2(CENTER) + Vector2(1, 1)          # in tiles
	for e in r["exits"]:
		for side in _side(int(e["dx"]), int(e["dy"])):
			var free: Array = GAPS[side].filter(func(g): return not taken.has(g))
			if free.is_empty():
				continue
			var g: Vector2i = free[0]
			taken[g] = true
			var along := Vector2i(0, 1) if side in ["left", "right"] else Vector2i(1, 0)
			var inward: Vector2i = {"left": Vector2i(1, 0), "right": Vector2i(-1, 0),
				"top": Vector2i(0, 1), "bottom": Vector2i(0, -1)}[side]
			var corner := g + inward
			if side == "right":
				corner.x -= 1
			if side == "bottom":
				corner.y -= 1
			_path(rows, CENTER, corner)
			for c in [g, g + along]:
				_set_cell(rows, c, ",")
				_set_cell(rows, c + inward, ",")
			exit_list.append({"id": e["id"], "name": e["name"], "cells": [g, g + along], "inward": inward, "side": side})
			if e["id"] == came_from:
				entry = Vector2(g) + Vector2(along) + Vector2(0.0 if along.x else 0.5, 0.0 if along.y else 0.5) + Vector2(inward) * 2.0
			break

	var spots := SPOTS.filter(func(s): return Vector2(s).distance_to(entry) > 4.0)
	var homes := []
	for i in r["creatures"].size():
		var s: Vector2i = spots[i % spots.size()]
		_path(rows, CENTER, s)
		homes.append(s)

	grid = rows.map(func(row): return "".join(PackedStringArray(row)))
	_draw_grid()
	var dark := ["floor", "cave", "chamber", "hall", "temple", "root", "rot_", "crevice", "depths", "web_"]
	world.modulate = Color(0.68, 0.68, 0.85) if dark.any(func(d): return d in id) else Color.WHITE

	for e in exit_list:
		gaps.append({"id": e["id"], "cells": e["cells"], "inward": e["inward"]})
		var label := _world_label(e["name"])
		var at: Vector2 = (Vector2(e["cells"][0]) + Vector2(e["cells"][1]) + Vector2.ONE) * 0.5 * TILE
		at += Vector2(e["inward"]) * TILE * 1.2
		var width := label.get_minimum_size().x
		label.position = Vector2(clampf(at.x - width / 2.0, 4, W * TILE - width - 4), clampf(at.y - 10, 4, H * TILE - 24))

	for i in r["creatures"].size():
		var c: Dictionary = r["creatures"][i]
		foes.append(_add_foe(c, (Vector2(homes[i]) + Vector2(0.5, 0.5)) * TILE))

	var at: Vector2 = entry * TILE
	if keep and came_from == "":
		at = stood
	_add_hero(at)
	rest_button.visible = r["place"]["safe"]
	games_button.visible = true
	sheet_button.visible = true
	pick_button.visible = not r["items"].is_empty()
	var note: String = " ".join(PackedStringArray(r["lines"]))
	if not r["items"].is_empty():
		note += ("  " if note else "") + "On the ground: " + ", ".join(PackedStringArray(r["items"]))
	_say(_status() + ("\n" + note if note else ""))


func _status() -> String:
	var h: Dictionary = data["hero"]
	return ("" if game_name == "" else game_name + " - ") + "%s    HP %d/%d  Lv %d  XP %d  Bio %d" % [data["place"]["name"], int(data["hero"]["hp"]) if int(data["hero"]["hp"]) > 0 else int(h["max_hp"]),
		int(h["max_hp"]), int(h["level"]), int(h["xp"]), int(h["biomass"])]


func _world_label(text: String) -> Label:
	var l := _label(text, 12)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 6)
	l.z_index = 2
	world.add_child(l)
	return l


func _add_foe(c: Dictionary, at: Vector2) -> Dictionary:
	var node := Node2D.new()
	node.position = at
	world.add_child(node)
	var art := _art_for(c["name"])
	var s := Sprite2D.new()
	if art and not "Ant" in c["name"]:          # a small framed cut of the painting
		var side: float = minf(art.get_width(), art.get_height())
		var cut := AtlasTexture.new()
		cut.atlas = art
		cut.region = Rect2((art.get_width() - side) / 2.0, (art.get_height() - side) * 0.65, side, side)
		s.texture = cut
		s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		s.scale = Vector2.ONE * (46.0 / side)
		var frame := ColorRect.new()
		frame.color = Color("d8dcf5")
		frame.position = Vector2(-25, -25)
		frame.size = Vector2(50, 50)
		node.add_child(frame)
	else:
		s.texture = ant_small if "Ant" in c["name"] else beast_small
		s.scale = Vector2(3, 3)
	node.add_child(s)
	var label := _label(c["name"], 11)
	label.add_theme_color_override("font_outline_color", Color.BLACK)
	label.add_theme_constant_override("outline_size", 5)
	node.add_child(label)
	label.position = Vector2(-label.get_minimum_size().x / 2.0, 24)
	if not c["alive"]:
		node.modulate = Color(0.45, 0.45, 0.5)
	return {"id": c["id"], "name": c["name"], "node": node, "home": at, "alive": c["alive"]}


func _sprite(tex: Texture2D, pos: Vector2, scale_by := 2.0) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = tex
	s.position = pos
	s.scale = Vector2(scale_by, scale_by)
	world.add_child(s)
	return s


func _walkable(p: Vector2) -> bool:
	for off in [Vector2(-9, 4), Vector2(9, 4), Vector2(-9, 13), Vector2(9, 13)]:
		var q: Vector2 = p + off
		var cell := Vector2i(int(q.x / TILE), int(q.y / TILE))
		if q.x < 0 or q.y < 0 or cell.y >= grid.size() or cell.x >= grid[0].length():
			return false
		if grid[cell.y][cell.x] in ["T", "o"]:
			return false
	return true


func _direction() -> Vector2:
	var d := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	for v in held.values():
		d += v
	return d.limit_length(1.0)


func _process(delta: float) -> void:
	walk_time += delta
	if ant_marker:
		ant_marker.position = ANT * TILE + Vector2(sin(walk_time * 1.7) * 10.0, sin(walk_time * 3.1) * 2.0)
	for i in foes.size():
		if foes[i]["alive"]:
			foes[i]["node"].position = foes[i]["home"] + Vector2(sin(walk_time * 1.7 + i) * 6.0, sin(walk_time * 3.1 + i) * 2.0)
	if mode != "map" or link_box.visible or games_box.visible or sheet_screen.visible or busy:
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
	if not real:
		if ant_alive and hero_pos.distance_to(ant_marker.position) < 30.0:
			_start_battle("ant")
		return
	for f in foes:
		var near: float = hero_pos.distance_to(f["node"].position)
		if f["id"] == skip_foe:
			if near > 56.0:
				skip_foe = ""
		elif near < 32.0:
			_start_battle(f["id"])
			return
	var feet := hero_pos + Vector2(0, 8)
	var here := Vector2i(int(feet.x / TILE), int(feet.y / TILE))
	for g in gaps:
		if here in g["cells"]:
			_travel(g)
			return


func _travel(gap: Dictionary) -> void:
	busy = true
	var from := place_id
	var r = await _ask("move", {"to": gap["id"]})
	busy = false
	if r is Dictionary and r["place"]["id"] != from:
		skip_foe = ""
		_show_place(r, from)
		return
	hero_pos += Vector2(gap["inward"]) * TILE * 1.5            # locked or no signal: step back
	hero.position = hero_pos
	camera.position = hero_pos
	_say(" ".join(PackedStringArray(r["lines"])) if r is Dictionary else str(r))


func _map_action(what: String) -> void:
	if busy or not real:
		return
	busy = true
	var r = await _ask(what)
	busy = false
	if r is Dictionary:
		_show_place(r, "")
	else:
		_say(str(r))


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
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(top)
	banner = _label("", 13)
	banner.custom_minimum_size = Vector2(350, 0)
	banner.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	top.add_child(banner)
	_place(top, Control.PRESET_TOP_LEFT)

	var link_button := _button("Link", _open_link)
	link_button.custom_minimum_size = Vector2(70, 32)
	root.add_child(link_button)
	_place(link_button, Control.PRESET_TOP_RIGHT)
	link_button.grow_horizontal = Control.GROW_DIRECTION_BEGIN

	var actions := HBoxContainer.new()   # bottom right: only what makes sense here
	actions.alignment = BoxContainer.ALIGNMENT_END
	root.add_child(actions)
	rest_button = _button("Rest", _map_action.bind("rest"))
	pick_button = _button("Pick up", _map_action.bind("pickup"))
	actions.add_child(rest_button)
	actions.add_child(pick_button)
	actions.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_KEEP_SIZE, 12)
	actions.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	actions.grow_vertical = Control.GROW_DIRECTION_BEGIN

	games_button = _button("Games", _open_games)
	games_button.custom_minimum_size = Vector2(80, 32)
	games_button.visible = false
	root.add_child(games_button)
	games_button.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	games_button.offset_left = -170
	games_button.offset_right = -90
	games_button.offset_top = 10
	games_button.offset_bottom = 42

	sheet_button = _button("Sheet", _open_sheet)
	sheet_button.visible = false
	root.add_child(sheet_button)
	sheet_button.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	sheet_button.offset_left = -260
	sheet_button.offset_right = -180
	sheet_button.offset_top = 10
	sheet_button.offset_bottom = 42
	sheet_button.custom_minimum_size = Vector2(80, 32)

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
	link_status = _label("Empty = practice map. With a link, fights count on your save.", 12)
	link_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	link_status.custom_minimum_size = Vector2(460, 0)
	v.add_child(link_status)
	var row := HBoxContainer.new()
	v.add_child(row)
	row.add_child(_button("Save", _save_link))
	row.add_child(_button("Close", func(): link_box.visible = false))

	games_box = _panel()                 # the menu of saved games
	games_box.visible = false
	root.add_child(games_box)
	var menu := VBoxContainer.new()
	menu.custom_minimum_size = Vector2(440, 0)
	games_box.add_child(menu)
	menu.add_child(_label("Which game?", 16))
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(440, 130)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	menu.add_child(scroll)
	games_list = VBoxContainer.new()
	games_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(games_list)
	var maker := HBoxContainer.new()
	menu.add_child(maker)
	name_edit = LineEdit.new()
	name_edit.placeholder_text = "Name for a new game"
	name_edit.max_length = 24
	name_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	maker.add_child(name_edit)
	maker.add_child(_button("Create", _create_game))
	games_status = _label("", 12)
	games_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	games_status.custom_minimum_size = Vector2(440, 0)
	menu.add_child(games_status)
	menu.add_child(_button("Close", func(): games_box.visible = false))


func _open_sheet() -> void:
	held.clear()
	games_box.visible = false
	link_box.visible = false
	sheet_screen.open()


func sheet_closed() -> void:
	if real:
		_connect_server()          # Bio-Mass and HP may have changed


func _open_link() -> void:
	held.clear()
	link_status.text = "Empty = practice map. With a link, fights count on your save."
	games_box.visible = false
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
		link_status.text = "Saved. Practice map."
		ant_alive = true
		_show_practice("Mossy Path (practice).")
		return
	link_status.text = "Trying..."
	var r = await _ask_games()
	if r is Dictionary:
		link_box.visible = false
		_open_games(r)
	else:
		link_status.text = str(r)


# ---------------------------------------------------------------- the menu of saved games

func _open_games(answer = null) -> void:
	held.clear()
	link_box.visible = false
	busy = true
	var r = answer if answer is Dictionary else await _ask_games()
	busy = false
	if not r is Dictionary:
		if real:
			_say(str(r))
		else:
			_say(str(r) + "\nPractice map for now. Tap Link to try again.")
		return
	for old in games_list.get_children():
		games_list.remove_child(old)
		old.queue_free()
	for g in r["games"]:
		var text := "%s  -  level %d, %s" % [g["name"], int(g["level"]), g["place"]]
		if g["id"] == game_id:
			text = "> " + text
		var b := _button(text, _choose_game.bind(g["id"], g["name"]))
		b.clip_text = true
		games_list.add_child(b)
	games_status.text = ""
	name_edit.text = ""
	games_box.visible = true
	games_box.reset_size()
	_place(games_box, Control.PRESET_CENTER_TOP, 8)   # top half: the keyboard covers the bottom
	games_box.grow_horizontal = Control.GROW_DIRECTION_BOTH


func _choose_game(id: String, chosen_name: String) -> void:
	if busy:
		return
	var before := [game_id, game_name]
	game_id = id
	game_name = chosen_name
	busy = true
	var r = await _ask("look")
	busy = false
	if not r is Dictionary:
		game_id = before[0]
		game_name = before[1]
		games_status.text = str(r)
		return
	var f := FileAccess.open(GAME_FILE, FileAccess.WRITE)
	f.store_string(game_id)
	f.close()
	games_box.visible = false
	place_id = ""
	skip_foe = ""
	_show_place(r, "")


func _create_game() -> void:
	if busy:
		return
	busy = true
	var r = await _ask_games({"new": name_edit.text})
	busy = false
	if not r is Dictionary:
		games_status.text = str(r)
	elif r.has("error"):
		games_status.text = r["error"]
	else:
		name_edit.release_focus()
		for g in r["games"]:
			if g["id"] == r["current"]:
				_choose_game(g["id"], g["name"])


func _say(text: String) -> void:
	banner.text = text
	banner.get_parent().reset_size()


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
	if mode != "map" or link_box.visible or games_box.visible or sheet_screen.visible:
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

func _start_battle(id: String) -> void:
	mode = "battle"
	foe_id = id
	held.clear()
	menu_layer.visible = false
	last_status = ""
	_build_battle()
	_set_buttons(false, false, false)
	var foe_name := "Giant Ant"
	for f in foes:
		if f["id"] == id:
			foe_name = f["name"]
	_set_picture(foe_name)
	log_label.text = "%s blocks the way!" % foe_name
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
	busy = true
	var r
	if real:
		r = await _ask("face", {"foe": id})
	else:
		local = {"hp": 10, "ant": 5, "absorbed": false}
		r = _local("start")
	busy = false
	if r is Dictionary:
		_show(r)
	else:
		log_label.text = str(r)
		_set_buttons(false, false, true)


func _set_picture(foe_name: String) -> void:
	var art := TextureRect.new()
	var painted := _art_for(foe_name)
	art.texture = painted if painted else (ant_small if "Ant" in foe_name else beast_small)
	art.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR if painted else CanvasItem.TEXTURE_FILTER_NEAREST
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED if painted else TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	art.set_anchors_preset(Control.PRESET_FULL_RECT)
	picture.add_child(art)
	picture.move_child(art, 0)
	ant_node = art
	enemy_label.text = foe_name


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

	picture = Control.new()                      # left: the painting, Halon in front
	picture.custom_minimum_size = Vector2(240, 0)
	picture.clip_contents = true
	columns.add_child(picture)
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
	log_label = RichTextLabel.new()
	log_label.scroll_following = true
	log_label.add_theme_font_size_override("normal_font_size", 13)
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
	if real:
		r = await _ask(what, {"foe": foe_id})
		if not r is Dictionary:
			log_label.text = str(r) + "\nPress again, or Run."
			_set_buttons(last_status == "fight", last_status == "won", true)
			busy = false
			return
	else:
		r = _local(what)
	_show(r)
	busy = false


func _show(r: Dictionary) -> void:
	if real:
		data = r
	var status: String = r["status"]
	var hp := int(r["hero"]["hp"])
	var hurt := last_status != "" and hp < hero_bar.value
	hero_label.text = "Halon  HP %d/%d" % [hp, int(r["hero"]["max_hp"])]
	hero_bar.max_value = r["hero"]["max_hp"]
	hero_bar.value = hp
	var struck := false
	if r.has("enemy"):
		var foe := int(r["enemy"]["hp"])
		enemy_bar.max_value = r["enemy"]["max_hp"]
		struck = last_status != "" and foe < enemy_bar.value
		enemy_bar.value = foe
		var foe_name: String = r["enemy"].get("name", "Giant Ant")
		enemy_label.text = "%s  HP %d/%d" % [foe_name, foe, int(r["enemy"]["max_hp"])]
	log_label.text = "\n".join(PackedStringArray(r["lines"]))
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
	if real:
		skip_foe = "" if lost else foe_id
		_show_place(data, "")          # after a death this is the Spawn Pool
		return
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
	if ant_marker:
		ant_marker.visible = true
		_say("Another Giant Ant is marching on the path.")


# ---------------------------------------------------------------- the two sets of dice

## Ask the server about your game. Returns a Dictionary, or a String saying what went wrong.
func _ask(what: String, extra := {}):
	var r = await _request("/api/phone", {"do": what}.merged(extra))
	if r is Dictionary and not r.has("place"):
		return "The server sent an answer the app doesn't understand."
	return r


## The list of games; with {"new": name} it makes one first.
func _ask_games(body := {}):
	var r = await _request("/api/games", body)
	if r is Dictionary and not (r.has("games") or r.has("error")):
		return "The server sent an answer the app doesn't understand."
	return r


func _request(route: String, body: Dictionary):
	var parts := RegEx.create_from_string("^(http://[^/?]+)/?(?:\\?key=([A-Za-z0-9_-]+))?$").search(link)
	if parts == null:
		return "That doesn't look like a game link (http://...:8000/?key=...)."
	var cookie := "Cookie: rpg_game=" + game_id
	if parts.get_string(2) != "":
		cookie += "; rpg_key=" + parts.get_string(2)
	var http := HTTPRequest.new()
	http.timeout = 30.0                # a story being written in the browser game comes first
	add_child(http)
	var method := HTTPClient.METHOD_GET if body.is_empty() else HTTPClient.METHOD_POST
	var err := http.request(parts.get_string(1) + route, ["Content-Type: application/json", cookie], method,
		"" if body.is_empty() else JSON.stringify(body))
	if err != OK:
		http.queue_free()
		return "Can't reach the server."
	var res: Array = await http.request_completed
	http.queue_free()
	if res[0] != HTTPRequest.RESULT_SUCCESS:
		return "Can't reach the server. Is Tailscale on?"
	if res[1] == 403:
		return "The server says Locked: the key in the link is wrong or missing."
	if res[1] == 404:
		return "The server answered, but its game is too old for this app."
	var data_in = JSON.parse_string(res[3].get_string_from_utf8())
	if res[1] != 200 or not data_in is Dictionary:
		return "The server sent an answer the app doesn't understand."
	return data_in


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
