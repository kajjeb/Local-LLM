extends Node2D
## The slime RPG on a phone: walk the world, fight, absorb.
##
## The phone only draws. Linked to the server, it shows your real game: the places,
## creatures, dice and save all belong to scripts/rpg_phone.py there. Without a link,
## or when the server can't be reached, a one-map practice fight runs on the phone.
## The scenery and the slime in gfx/ are drawn by style/scenery.py. The paintings, and the
## creature sprites made from them, are copied into art/ at build time.

const Sheet := preload("res://sheet.gd")
const TILE := 24                # one map tile, in art pixels
const ZOOM := 1.0               # about this many screen points per art pixel
const SPEED := 110.0             # walking speed, art pixels per second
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
const Terrain := preload("res://terrain.gd")
const ALIASES := {"goblin-tracker": "goblin-scout", "sovereign-of-the-corrupted-web": "corrupted-web-sovereign",
	"the-smouldering-king": "smouldering-king"}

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

var gfx := {}                   # the scenery and slime pictures by name
var grounds := {}               # painted ground per map, so coming back is quick
var dens := {}                  # where each creature of a place lives: place -> id -> tile
var beast_small: Texture2D
var rest_button: Button
var talk_button: Button
var talk_box: PanelContainer       # the talk window, while it is open
var folk: Array = []               # people on this map: {who, node}
var company: Array = []            # followers with a quest to give or take back here
var menu_button: Button
var link_button: Button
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
var zoom := ZOOM                # ZOOM, fitted to this screen by _fit_zoom
var pond: Sprite2D
var pad: Control
var battle: CanvasLayer
var menu_layer: CanvasLayer
var link_box: PanelContainer
var link_edit: LineEdit
var link_status: Label
var banner: Label

var held := {}                  # finger index -> direction from the d-pad
var log_label: RichTextLabel
var enemy_button: Button
var hero_button: Button
var hero_bar: ProgressBar
var enemy_bar: ProgressBar
var buttons := {}
var foe: Dictionary = {}        # the creature being fought: its entry in foes
var fight_spot := Vector2.ZERO  # where Halon stands to fight it
var cover: TextureRect          # the book's cover, behind the menu of games
var title_screen: CanvasLayer   # shown when the app starts, until the screen is touched
var portrait: Control           # the painting, when the enemy's name is tapped
var acting := false             # a blow is being shown
var cornered := false           # HP low: Halon shows his dark side
var happy_until := 0.0          # walk_time until which he beams
var friends: Array = []          # allies walking with Halon: {name, sprite}
var trail: Array = []            # where Halon has just been, for them to follow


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
	_show_title()


## The title screen: the cover, the version, and a wait for a touch.
func _show_title() -> void:
	title_screen = CanvasLayer.new()
	title_screen.layer = 5
	add_child(title_screen)
	var back := ColorRect.new()
	back.color = Color("060a1e")
	back.set_anchors_preset(Control.PRESET_FULL_RECT)
	back.gui_input.connect(_title_input)
	title_screen.add_child(back)
	if ResourceLoader.exists("res://art/cover.webp"):
		var art := TextureRect.new()
		art.texture = load("res://art/cover.webp")
		art.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		art.mouse_filter = Control.MOUSE_FILTER_IGNORE
		back.add_child(art)
		art.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		art.offset_top = 6
		art.offset_bottom = -44                     # the words get their own strip below
	else:
		var name := _label("Slime RPG", 40)
		name.mouse_filter = Control.MOUSE_FILTER_IGNORE
		back.add_child(name)
		name.set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
	var version := _label("Version %s" % ProjectSettings.get_setting("application/config/version", "?"), 11)
	version.add_theme_color_override("font_color", Color("9aa0c8"))
	back.add_child(version)
	version.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_MINSIZE, 10)
	var touch := _label("Touch screen to continue", 16)
	touch.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	touch.add_theme_color_override("font_color", Color("ffd479"))
	back.add_child(touch)
	touch.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE, Control.PRESET_MODE_MINSIZE, 12)
	var blink := touch.create_tween().set_loops()
	blink.tween_property(touch, "modulate:a", 0.25, 0.7)
	blink.tween_property(touch, "modulate:a", 1.0, 0.7)


## On the finger lifting, so the same touch can't press anything on the next screen.
func _title_input(event: InputEvent) -> void:
	if title_screen and event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
		title_screen.queue_free()
		title_screen = null
		if link != "":
			_open_games()              # which game? asked every time the app starts


func _notification(what: int) -> void:
	# back from another app: the browser game may have moved Halon
	if what == NOTIFICATION_APPLICATION_RESUMED and not title_screen and real and mode == "map" and not busy and not games_box.visible and not sheet_screen.visible and not talk_box:
		_connect_server()


# ---------------------------------------------------------------- pictures

func _pic(name: String) -> Texture2D:
	if not gfx.has(name):
		gfx[name] = load("res://gfx/%s.png" % name)
	return gfx[name]


func _make_art() -> void:
	var rows := [
		"................", "................", "..k..........k..", "..kk........kk..",
		"..kkk......kkk..", "..kkkkkkkkkkkk..", ".kkkkkkkkkkkkkk.", ".kkrrkkkkkkrrkk.",
		".kkrrkkkkkkrrkk.", ".kkkkkkkkkkkkkk.", "..kkkwkwwkwkkk..", "...kkkkkkkkkk...",
		"....kkk..kkk....", "....kk....kk....", "................", "................"]
	var colors := {"k": Color("3b2b4a"), "r": Color("ffb03a"), "w": Color("e8e0d0")}
	var img := Image.create(16, 16, false, Image.FORMAT_RGBA8)
	for y in 16:
		for x in 16:
			if colors.has(rows[y][x]):
				img.set_pixel(x, y, colors[rows[y][x]])
	img.resize(32, 32, Image.INTERPOLATE_NEAREST)
	beast_small = ImageTexture.create_from_image(img)


func _slug_names(creature: String) -> Array:
	var slug := creature.to_lower().replace(" ", "-")
	var base := slug.trim_suffix("-reborn")               # the frontier's later, deeper copies
	while base.begins_with("deeper-"):
		base = base.trim_prefix("deeper-")
	return [slug, ALIASES.get(slug, slug), slug.trim_prefix("elite-"), ALIASES.get(base, base)]


## The painting of a creature, or null.
func _art_for(creature: String) -> Texture2D:
	for name in _slug_names(creature):
		if ResourceLoader.exists("res://art/%s.webp" % name):
			return load("res://art/%s.webp" % name)
	return null


## The little figure of a creature on the map: made from its painting, or drawn.
func _sprite_for(creature: String) -> Texture2D:
	for name in _slug_names(creature):
		if ResourceLoader.exists("res://art/sprites/%s.png" % name):
			return load("res://art/sprites/%s.png" % name)
	return _pic("ant0") if "Ant" in creature else beast_small


## Halon's face follows how he feels: cute when calm, a toothy grin in a fight,
## his dark form when cornered, a beam after a good meal.
func _slime(pose: String) -> Texture2D:
	if cornered and pose in ["fierce0", "fierce1", "leap", "splat", "idle0", "idle1"]:
		pose = {"fierce0": "rage0", "fierce1": "rage1", "idle0": "rage0", "idle1": "rage1",
			"leap": "rage-leap", "splat": "rage-splat"}[pose]
	elif walk_time < happy_until and pose.begins_with("idle"):
		pose = "happy"
	return _pic("slime-" + pose)


## Stand a picture on its feet: its position is then where it touches the ground.
func _stand(s: Sprite2D, tex: Texture2D, lift := 0.0) -> void:
	s.texture = tex
	s.centered = false
	s.offset = Vector2(-int(tex.get_width() / 2.0), -tex.get_height() + 2 - int(lift))


func _thing(tex: Texture2D, feet: Vector2) -> Sprite2D:
	var s := Sprite2D.new()
	_stand(s, tex)
	s.position = feet
	world.add_child(s)
	return s


func _flat(tex: Texture2D, at: Vector2, z: int) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = tex
	s.centered = false
	s.position = at
	s.z_index = z
	world.add_child(s)
	return s


# ---------------------------------------------------------------- the map

func _clear_world() -> void:
	if camera:
		camera.queue_free()
		camera = null
	if world:
		world.queue_free()
	world = Node2D.new()
	world.y_sort_enabled = true          # whoever stands lower is in front
	add_child(world)
	move_child(world, 0)
	foes = []
	gaps = []
	ant_marker = null
	pond = null
	friends = []
	trail = []
	folk = []
	company = []


## Grass with the paths worn into it, their edges a little ragged.
func _ground_texture(key: String) -> Texture2D:
	var made_for := key + str("".join(PackedStringArray(grid)).hash())    # a new road changes the land
	if grounds.has(made_for):
		return grounds[made_for]
	var cols: int = grid[0].length()
	var rows_n := grid.size()
	var mask := Image.create(cols, rows_n, false, Image.FORMAT_L8)
	for y in rows_n:
		for x in cols:
			mask.set_pixel(x, y, Color.WHITE if grid[y][x] == "," else Color.BLACK)
	var width := cols * TILE
	var height := rows_n * TILE
	mask.resize(width, height, Image.INTERPOLATE_BILINEAR)
	var soft := mask.get_data()
	var noise := FastNoiseLite.new()
	noise.seed = hash(key)
	noise.frequency = 0.11
	var img: Image = _pic("grass").get_image()
	img.convert(Image.FORMAT_RGBA8)
	img.crop(width, height)
	var dirt: Image = _pic("dirt").get_image()
	dirt.convert(Image.FORMAT_RGBA8)
	dirt.crop(width, height)
	var out := img.get_data()
	var brown := dirt.get_data()
	var inside := PackedByteArray()
	inside.resize(width * height)
	for y in height:
		for x in width:
			var i := y * width + x
			if soft[i] < 50:
				continue
			if soft[i] / 255.0 + noise.get_noise_2d(x, y) * 0.35 > 0.5:
				inside[i] = 1
				var edge := y > 1 and inside[i - width * 2] == 0
				for c in 3:
					out[i * 4 + c] = int(brown[i * 4 + c] * (0.6 if edge else 1.0))
	var forest := Image.create(cols, rows_n, false, Image.FORMAT_L8)
	for y in rows_n:
		for x in cols:
			forest.set_pixel(x, y, Color.WHITE if grid[y][x] == "T" else Color.BLACK)
	forest.resize(width, height, Image.INTERPOLATE_BILINEAR)
	var shade := forest.get_data()
	for i in width * height:
		if shade[i] > 20:
			var keep := 1.0 - 0.42 * shade[i] / 255.0
			for c in 3:
				out[i * 4 + c] = int(out[i * 4 + c] * keep)
	var made := ImageTexture.create_from_image(Image.create_from_data(width, height, false, Image.FORMAT_RGBA8, out))
	grounds[made_for] = made
	return made


## Whole screen pixels per art pixel keep the pixel art even, and the view must
## never be wider than the map.
func _fit_zoom() -> void:
	var scale := get_viewport().get_final_transform().get_scale().x
	var view := get_viewport().get_visible_rect().size
	var fill := maxf(view.x / (grid[0].length() * TILE), view.y / (grid.size() * TILE))
	zoom = maxf(maxf(roundf(scale * ZOOM), 1.0) / scale, fill)


## Lay out the scenery for `grid`: the ground, a rock bank on top, trees round the edge.
func _draw_grid(key: String) -> void:
	_fit_zoom()                                     # before any label is sized
	var cols: int = grid[0].length()
	var rows_n := grid.size()
	_flat(_ground_texture(key), Vector2.ZERO, -3)
	var bank := AtlasTexture.new()
	bank.atlas = _pic("ledge")
	bank.region = Rect2(0, 0, cols * TILE, 58)
	_flat(bank, Vector2(0, -22), -2)
	for x in cols - 1:                              # steps wherever a path leaves to the north
		if grid[0][x] == "," and grid[0][x + 1] == "," and (x == 0 or grid[0][x - 1] != ","):
			_flat(_pic("steps"), Vector2(x * TILE - 4, -20), -1)
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(key) + 7
	var water := []
	for y in rows_n:
		for x in cols:
			var c: String = grid[y][x]
			var feet := Vector2(x + 0.5, y + 1) * TILE
			var border := x == 0 or y == 0 or x == cols - 1 or y == rows_n - 1
			if c == "o":
				water.append(Vector2i(x, y))
			elif c == "f":
				_flat(_pic("flowers%d" % rng.randi_range(0, 2)), feet - Vector2(11, 18), -1)
			elif c == "T" and border:
				if x == 0 or x == cols - 1:
					if y % 2 == 1:
						_thing(_pic("tree%d" % rng.randi_range(0, 2)), feet + Vector2(-6 if x == 0 else 6, 6))
				elif y == 0:
					if x % 3 == 1 and not _path_near(x, 0):
						_thing(_pic("tree%d" % rng.randi_range(1, 2)), Vector2(feet.x, 2))
				elif x % 2 == 1:
					_thing(_pic("bush%d" % rng.randi_range(0, 2)), feet + Vector2(0, 8))
			elif c == "T":
				# a tree where its crown covers only forest, bushes along the edge
				var deep: bool = y > 2 and grid[y - 1][x] == "T" and grid[y - 2][x] == "T" and grid[y - 3][x] == "T" \
					and grid[y - 1][x - 1] == "T" and grid[y - 1][x + 1] == "T"
				if deep and y % 2 == 0 and (x + y / 2) % 2 == 0:
					_thing(_pic("tree%d" % rng.randi_range(0, 2)), feet + Vector2(rng.randi_range(-6, 6), rng.randi_range(-3, 3)))
				elif _open_near(x, y) or not deep:
					_thing(_pic("bush%d" % rng.randi_range(0, 2)), feet + Vector2(rng.randi_range(-3, 3), rng.randi_range(-4, 1)))
			elif c == "." and rng.randf() < 0.03:
				_flat(_pic("flowers%d" % rng.randi_range(0, 2)), feet - Vector2(11, 18), -1)
	if not water.is_empty():
		var sum := Vector2.ZERO
		for w in water:
			sum += Vector2(w) + Vector2(0.5, 0.5)
		pond = _flat(_pic("pond0"), sum / water.size() * TILE - Vector2(65, 41), -1)


func _open_near(x: int, y: int) -> bool:
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			if y + dy >= 0 and y + dy < grid.size() and grid[y + dy][x + dx] != "T":
				return true
	return false


func _path_near(x: int, y: int) -> bool:
	for dx in [-1, 0, 1]:
		if x + dx >= 0 and x + dx < grid[y].length() and grid[y][x + dx] == ",":
			return true
	return false


func _add_hero(at: Vector2) -> void:
	hero_pos = at
	hero = _thing(_pic("slime-idle0"), hero_pos)
	camera = Camera2D.new()
	_fit_zoom()
	camera.zoom = Vector2(zoom, zoom)
	camera.limit_left = 0
	camera.limit_top = 0
	camera.limit_right = grid[0].length() * TILE
	camera.limit_bottom = grid.size() * TILE
	add_child(camera)
	camera.position = hero_pos
	camera.make_current()
	camera.reset_smoothing()


func _show_practice(message: String) -> void:
	real = false
	cornered = false
	happy_until = 0.0
	place_id = ""
	menu_button.visible = false
	link_button.visible = true
	_clear_world()
	world.modulate = Color.WHITE
	grid = MAP
	_draw_grid("practice")
	ant_marker = _thing(_sprite_for("Giant Ant"), ANT * TILE)
	ant_marker.visible = ant_alive
	_add_hero(START * TILE)
	rest_button.visible = false
	pick_button.visible = false
	talk_button.visible = false
	_close_talk()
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


## Draw a place from what the server says is there. The same place always looks the same.
func _show_place(r: Dictionary, came_from: String) -> void:
	data = r
	real = true
	var id: String = r["place"]["id"]
	var keep := id == place_id                  # same place again: Halon stays where he stands
	var stood := hero_pos
	place_id = id
	_clear_world()

	var land: Dictionary = Terrain.build(id, r["exits"], r["place"]["safe"])
	grid = land["rows"]
	var entry := Vector2(land["middle"]) + Vector2(0.5, 1.0)          # in tiles
	var exit_list: Array = land["exits"]
	for e in exit_list:
		if e["id"] == came_from:
			var along := Vector2(0, 1) if e["side"] in ["left", "right"] else Vector2(1, 0)
			entry = Vector2(e["cells"][0]) + along + Vector2(0.0 if along.x else 0.5, 0.0 if along.y else 0.5) + Vector2(e["inward"]) * 2.0

	# each creature has its own clearing, and keeps it for as long as the app runs
	var spots: Array = land["spots"].filter(func(p): return Vector2(p).distance_to(entry) > 7.0)
	var alone: Array = spots.filter(func(p): return p in land["clearings"])      # one to a clearing first
	var known: Dictionary = dens.get_or_add(id, {})
	var taken := {}
	for c in r["creatures"]:
		if known.has(c["id"]):
			taken[known[c["id"]]] = true
	var homes := []
	for c in r["creatures"]:
		if not known.has(c["id"]):
			var free: Array = alone.filter(func(p): return not taken.has(p))
			if free.is_empty():
				free = spots.filter(func(p): return not taken.has(p))
			if free.is_empty():
				free = spots
			known[c["id"]] = free[absi(hash(id + str(c["id"]))) % free.size()]
			taken[known[c["id"]]] = true
		homes.append(known[c["id"]])
	var everyone: Array = r.get("people", [])
	var allies: Array = r.get("allies", [])          # already walking behind you: no second copy
	var people := everyone.filter(func(p): return not p["name"] in allies)
	var stands: Array = land["stands"].slice(0, people.size())
	_draw_grid(id)
	var dark := ["floor", "cave", "chamber", "hall", "temple", "root", "rot_", "crevice", "depths", "web_"]
	world.modulate = Color(0.68, 0.68, 0.85) if dark.any(func(d): return d in id) else Color.WHITE

	for e in exit_list:
		gaps.append({"id": e["id"], "cells": e["cells"], "inward": e["inward"]})
		var label := _world_label(e["name"])
		var at: Vector2 = (Vector2(e["cells"][0]) + Vector2(e["cells"][1]) + Vector2.ONE) * 0.5 * TILE
		at += Vector2(e["inward"]) * TILE * 1.2
		var width := label.get_minimum_size().x / zoom
		label.position = Vector2(clampf(at.x - width / 2.0, 4, grid[0].length() * TILE - width - 4), clampf(at.y - 6, 4, grid.size() * TILE - 14))

	for i in r["creatures"].size():
		var c: Dictionary = r["creatures"][i]
		foes.append(_add_foe(c, (Vector2(homes[i]) + Vector2(0.5, 0.9)) * TILE))

	for i in stands.size():
		folk.append(_add_person(people[i], (Vector2(stands[i]) + Vector2(0.5, 0.9)) * TILE))

	var at: Vector2 = entry * TILE
	if keep and came_from == "" and _walkable(stood):
		at = stood
	_set_mood(r["hero"])
	_add_hero(at)
	_add_friends(r.get("allies", []))
	company = everyone.filter(func(p): return p["name"] in allies)
	rest_button.visible = r["place"]["safe"]
	menu_button.visible = true
	link_button.visible = false
	pick_button.visible = not r["items"].is_empty()
	var note: String = " ".join(PackedStringArray(r["lines"]))
	if not r["items"].is_empty():
		note += ("  " if note else "") + "On the ground: " + ", ".join(PackedStringArray(r["items"]))
	_say(_status() + ("\n" + note if note else ""))


func _set_mood(h: Dictionary) -> void:
	cornered = int(h["hp"]) > 0 and int(h["hp"]) * 3 <= int(h["max_hp"])


func _status() -> String:
	var h: Dictionary = data["hero"]
	return ("" if game_name == "" else game_name + " - ") + "%s    HP %d/%d  Lv %d  XP %d  Bio %d" % [data["place"]["name"], int(data["hero"]["hp"]) if int(data["hero"]["hp"]) > 0 else int(h["max_hp"]),
		int(h["max_hp"]), int(h["level"]), int(h["xp"]), int(h["biomass"])]


func _world_label(text: String) -> Label:
	var l := _label(text, 12)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 6)
	l.scale = Vector2.ONE / zoom
	l.z_index = 5
	world.add_child(l)
	return l


func _add_foe(c: Dictionary, at: Vector2) -> Dictionary:
	var node := Node2D.new()
	node.position = at
	world.add_child(node)
	var shade := Sprite2D.new()
	shade.texture = _shadow_texture()
	var s := Sprite2D.new()
	_stand(s, _sprite_for(c["name"]))
	var wide: float = s.texture.get_width()
	shade.scale = Vector2(wide / 40.0, wide / 40.0)
	node.add_child(shade)
	node.add_child(s)
	var label := _label(c["name"], 11)
	label.add_theme_color_override("font_outline_color", Color.BLACK)
	label.add_theme_constant_override("outline_size", 5)
	label.scale = Vector2.ONE / zoom
	node.add_child(label)
	label.position = Vector2(-label.get_minimum_size().x / 2.0 / zoom, 3)
	if not c["alive"]:
		s.modulate = Color(0.45, 0.45, 0.5)
		s.flip_v = true
	return {"id": c["id"], "name": c["name"], "node": node, "sprite": s, "home": at, "alive": c["alive"],
		"reach": clampf(wide * 0.4, 22.0, 34.0)}


## Someone to talk to. "!" = a quest for you, "?" = one you can hand in.
func _add_person(who: Dictionary, at: Vector2) -> Dictionary:
	var node := Node2D.new()
	node.position = at
	world.add_child(node)
	var shade := Sprite2D.new()
	shade.texture = _shadow_texture()
	shade.scale = Vector2(0.6, 0.6)
	var s := Sprite2D.new()
	_stand(s, _sprite_for(_person_art(who["name"])))
	node.add_child(shade)
	node.add_child(s)
	var states: Array = who["quests"].map(func(q): return q["state"])
	var mark := " ?" if "ready" in states else " !" if "offer" in states else ""
	var label := _label(str(who["name"]) + mark, 11)
	label.add_theme_color_override("font_color", Color("ffd479") if mark else Color.WHITE)
	label.add_theme_color_override("font_outline_color", Color.BLACK)
	label.add_theme_constant_override("outline_size", 5)
	label.scale = Vector2.ONE / zoom
	node.add_child(label)
	label.position = Vector2(-label.get_minimum_size().x / 2.0 / zoom, 3)
	return {"who": who, "node": node}


func _person_art(who: String) -> String:
	if who == "Gribbit":
		return "Kroak Warrior"
	var slug := who.to_lower().replace(" ", "-")
	return who if ResourceLoader.exists("res://art/sprites/%s.png" % slug) else "warden"


## The person Halon is standing next to, or an empty dictionary.
func _near_person() -> Dictionary:
	for f in folk:
		if hero_pos.distance_to(f["node"].position) < 34.0:
			return f["who"]
	return {} if company.is_empty() else company[0]


# ---------------------------------------------------------------- talking and quests

func _open_talk(who: Dictionary = {}) -> void:
	if who.is_empty():
		who = _near_person()
	if who.is_empty() or busy:
		return
	held.clear()
	_talk_page(who, 0)


## One quest of theirs at a time, in a window like the old console games'.
func _talk_page(who: Dictionary, at: int) -> void:
	var list: Array = who["quests"]
	var text := '"%s"' % who["says"]
	var choices := []
	if not list.is_empty():
		var q: Dictionary = list[at % list.size()]
		var goals := "\n".join(PackedStringArray(q["goals"]))
		match q["state"]:
			"offer":
				text += "\n\n%s\n%s\n%s" % [q["name"], q["text"], goals]
				choices.append(["Accept", _quest.bind(who, "accept", q["id"])])
			"ready":
				text += "\n\n%s: done!\n%s" % [q["name"], goals]
				choices.append(["Hand in", _quest.bind(who, "turn_in", q["id"])])
			_:
				text += "\n\n%s: not done yet\n%s" % [q["name"], goals]
		if list.size() > 1:
			choices.append(["Next", _talk_page.bind(who, at + 1)])
	choices.append(["Bye", _close_talk])
	_show_talk(who["name"], text, choices)


func _quest(who: Dictionary, what: String, id: String) -> void:
	if busy:
		return
	busy = true
	var r = await _ask(what, {"skill": id})
	busy = false
	if not r is Dictionary:
		_show_talk(who["name"], str(r), [["OK", _close_talk]])
		return
	_show_place(r, "")                    # they may follow you now
	_show_talk(who["name"], "\n".join(PackedStringArray(r["lines"])), [["OK", _close_talk]])


func _show_talk(who: String, text: String, choices: Array) -> void:
	_close_talk()
	talk_box = _panel()
	talk_box.name = "talk"
	menu_layer.get_child(0).add_child(talk_box)
	var column := VBoxContainer.new()
	column.custom_minimum_size = Vector2(520, 0)
	talk_box.add_child(column)
	var title := _label(who, 15)
	title.add_theme_color_override("font_color", Color("ffd479"))
	column.add_child(title)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.custom_minimum_size = Vector2(520, 138)
	column.add_child(scroll)
	var words := _label(text, 13)
	words.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.mouse_filter = Control.MOUSE_FILTER_PASS
	scroll.add_child(words)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_END
	column.add_child(row)
	for c in choices:
		row.add_child(_button(c[0], c[1]))
	talk_box.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE, 8)
	talk_box.grow_horizontal = Control.GROW_DIRECTION_BOTH
	talk_box.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_show_walking(false)


func _close_talk() -> void:
	if talk_box:
		talk_box.queue_free()
		talk_box = null
		_show_walking(true)


## The d-pad and the buttons under the talk window make way for it.
func _show_walking(on: bool) -> void:
	pad.visible = on
	rest_button.get_parent().visible = on


func _shadow_texture() -> Texture2D:
	if not gfx.has("shadow"):
		var img := Image.create(40, 12, false, Image.FORMAT_RGBA8)
		for y in 12:
			for x in 40:
				if Vector2((x - 19.5) / 20.0, (y - 5.5) / 6.0).length() < 1.0:
					img.set_pixel(x, y, Color(0.02, 0.04, 0.12, 0.35))
		gfx["shadow"] = ImageTexture.create_from_image(img)
	return gfx["shadow"]


## The allies at your side walk behind Halon. (An older server does not name them.)
func _add_friends(names: Array) -> void:
	for i in names.size():
		var path := "res://art/sprites/%s.png" % String(names[i]).to_lower().replace(" ", "-")
		if not ResourceLoader.exists(path):
			continue
		var s := _thing(load(path), hero_pos + Vector2(-34.0 * (i + 1), -3.0))
		friends.append({"name": String(names[i]), "sprite": s})


func _follow() -> void:
	if trail.is_empty() or trail[0].distance_to(hero_pos) > 3.0:
		trail.push_front(hero_pos)
		if trail.size() > 120:
			trail.pop_back()
	for i in friends.size():
		var s: Sprite2D = friends[i]["sprite"]
		var k := (i + 1) * 11
		if k < trail.size():
			var to: Vector2 = trail[k]
			if to.distance_to(s.position) > 0.5:
				s.flip_h = to.x < s.position.x
				s.position = s.position.move_toward(to, SPEED * 1.6 * get_process_delta_time())


## An ally named in what just happened darts at the creature.
func _friends_strike(lines: Array, dealt: int) -> void:
	for f in friends:
		var name: String = f["name"]
		if not lines.any(func(l): return name in String(l)):
			continue
		var s: Sprite2D = f["sprite"]
		var home := s.position
		var t := create_tween()
		t.tween_property(s, "position", foe["node"].position + Vector2(signf(home.x - foe["node"].position.x) * 24, 4), 0.14)
		t.tween_property(s, "position", home, 0.2)
		await t.finished
		if dealt > 0 and lines.any(func(l): return name + ":" in String(l) and "HIT" in String(l)):
			var at: Vector2 = foe["node"].position + Vector2(0, -foe["sprite"].texture.get_height())
			_blink(foe["sprite"], Color(5, 5, 5))
			_number(at, str(dealt), Color.WHITE)
			dealt = 0


func _walkable(p: Vector2) -> bool:
	for off in [Vector2(-8, -6), Vector2(8, -6), Vector2(-8, 1), Vector2(8, 1)]:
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
	if pond:
		pond.texture = _pic("pond%d" % (int(walk_time * 6.0) % 6))
	var breathe := int(walk_time * 2.0)
	if ant_marker and mode == "map":
		ant_marker.position = ANT * TILE + Vector2(sin(walk_time * 1.7) * 8.0, 0)
		ant_marker.flip_h = cos(walk_time * 1.7) > 0
	for i in foes.size():
		var f: Dictionary = foes[i]
		if f["alive"]:
			f["sprite"].scale.y = 1.0 + 0.025 * sin(walk_time * 3.0 + i)
			if mode == "map":
				f["node"].position = f["home"] + Vector2(sin(walk_time * 0.9 + i) * 5.0, 0)
	if mode == "battle":
		if not acting:
			_stand(hero, _slime(("idle%d" if last_status in ["won", "absorbed"] else "fierce%d") % (breathe % 2)))
		return
	var beside := _near_person()
	talk_button.visible = not beside.is_empty()
	if not beside.is_empty():
		var states: Array = beside["quests"].map(func(q): return q["state"])
		talk_button.text = str(beside["name"]) + (" ?" if "ready" in states else " !" if "offer" in states else "")
	if link_box.visible or games_box.visible or sheet_screen.visible or busy or talk_box:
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
		var hop := fmod(walk_time * 2.6, 1.0)                    # slimes hop and squash
		_stand(hero, _slime("hop0" if hop < 0.15 or hop > 0.85 else "hop1"), sin(hop * PI) * 5.0)
	else:
		_stand(hero, _slime("idle%d" % (breathe % 2)))
	hero.position = hero_pos.round()
	hero.flip_h = facing < 0
	camera.position = hero_pos
	_follow()
	if not real:
		if ant_alive and hero_pos.distance_to(ant_marker.position) < 24.0:
			_start_battle("ant")
		return
	for f in foes:
		var near: float = hero_pos.distance_to(f["node"].position)
		if f["id"] == skip_foe:
			if near > f["reach"] + 20.0:
				skip_foe = ""
		elif near < f["reach"]:
			_start_battle(f["id"])
			return
	var here := Vector2i(int(hero_pos.x / TILE), int((hero_pos.y - 3) / TILE))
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
	banner.custom_minimum_size = Vector2(440, 0)
	banner.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	top.add_child(banner)
	_place(top, Control.PRESET_TOP_LEFT)

	link_button = _button("Link", _open_link)          # practice only; after that it is in the menu
	link_button.custom_minimum_size = Vector2(70, 32)
	root.add_child(link_button)
	_place(link_button, Control.PRESET_TOP_RIGHT)
	link_button.grow_horizontal = Control.GROW_DIRECTION_BEGIN

	var actions := HBoxContainer.new()   # bottom right: only what makes sense here
	actions.alignment = BoxContainer.ALIGNMENT_END
	root.add_child(actions)
	rest_button = _button("Rest", _map_action.bind("rest"))
	pick_button = _button("Pick up", _map_action.bind("pickup"))
	talk_button = _button("Talk", _open_talk)
	talk_button.visible = false
	actions.add_child(talk_button)
	actions.add_child(rest_button)
	actions.add_child(pick_button)
	actions.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_KEEP_SIZE, 12)
	actions.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	actions.grow_vertical = Control.GROW_DIRECTION_BEGIN

	menu_button = _button("Menu", _open_sheet)
	menu_button.custom_minimum_size = Vector2(80, 32)
	menu_button.visible = false
	root.add_child(menu_button)
	_place(menu_button, Control.PRESET_TOP_RIGHT)
	menu_button.grow_horizontal = Control.GROW_DIRECTION_BEGIN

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

	if ResourceLoader.exists("res://art/cover.webp"):
		cover = TextureRect.new()
		cover.texture = load("res://art/cover.webp")
		cover.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		cover.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		cover.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		cover.mouse_filter = Control.MOUSE_FILTER_STOP
		cover.visible = false
		root.add_child(cover)
		cover.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		var night := ColorRect.new()
		night.color = Color("060a1e")
		night.show_behind_parent = true
		night.mouse_filter = Control.MOUSE_FILTER_IGNORE
		cover.add_child(night)
		night.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	games_box = _panel()                 # the menu of saved games
	games_box.visible = false
	root.add_child(games_box)
	games_box.visibility_changed.connect(func():
		if cover:
			cover.visible = games_box.visible)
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
	_close_talk()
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
	_close_talk()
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
	if title_screen or mode != "map" or link_box.visible or games_box.visible or sheet_screen.visible or talk_box:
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


# ---------------------------------------------------------------- the fight, right on the map

func _start_battle(id: String) -> void:
	mode = "battle"
	foe_id = id
	held.clear()
	menu_layer.visible = false
	last_status = ""
	if real:
		for f in foes:
			if f["id"] == id:
				foe = f
	else:                                     # the practice ant
		var node := Node2D.new()
		node.position = ant_marker.position
		world.add_child(node)
		var s := Sprite2D.new()
		_stand(s, ant_marker.texture)
		node.add_child(s)
		ant_marker.visible = false
		foe = {"id": "ant", "name": "Giant Ant", "node": node, "sprite": s, "alive": true, "home": node.position}
	_build_battle()
	_set_buttons(false, false, false)
	enemy_button.text = foe["name"]
	log_label.text = "%s blocks the way!" % foe["name"]

	# Halon takes a stance beside it and the camera frames the two
	var at: Vector2 = foe["node"].position
	var side := -1.0 if hero_pos.x <= at.x else 1.0
	var room: float = foe["sprite"].texture.get_width() / 2.0 + 30.0
	if not _walkable(at + Vector2(side * room, 4)):       # not into the trees
		side = -side
	fight_spot = at + Vector2(side * room, 4)
	hero.flip_h = side > 0
	foe["sprite"].flip_h = side > 0           # most of them are painted looking left
	camera.limit_bottom = grid.size() * TILE + int(140 / zoom)        # room under the fighters for the windows
	acting = true
	var t := create_tween().set_parallel()
	t.tween_property(hero, "position", fight_spot, 0.3)
	t.tween_property(camera, "position", (fight_spot + at) / 2.0 + Vector2(side * 14.0 * friends.size(), 4), 0.35)
	for i in friends.size():
		var s: Sprite2D = friends[i]["sprite"]
		var spot := fight_spot + Vector2(side * (34.0 + 26.0 * i), -6.0 if i % 2 == 0 else 16.0)
		s.flip_h = side > 0
		t.tween_property(s, "position", spot, 0.35)
	_stand(hero, _slime("leap"))
	busy = true
	var r
	if real:
		r = await _ask("face", {"foe": id})
	else:
		local = {"hp": 10, "ant": 5, "absorbed": false}
		r = _local("start")
	await get_tree().create_timer(0.3).timeout
	acting = false
	busy = false
	if r is Dictionary:
		await _show(r, "face")
	else:
		log_label.text = str(r)
		_set_buttons(false, false, true)


func _bar(color: Color) -> ProgressBar:
	var b := ProgressBar.new()
	b.show_percentage = false
	b.custom_minimum_size = Vector2(120, 8)
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var fill := StyleBoxFlat.new()
	fill.bg_color = color
	var back := StyleBoxFlat.new()
	back.bg_color = Color(0, 0, 0, 0.6)
	b.add_theme_stylebox_override("fill", fill)
	b.add_theme_stylebox_override("background", back)
	return b


var mana_bar: ProgressBar
var mana_label: Label
var party_label: Label
var tech_box: PanelContainer      # the Tech list, while it is open


func _build_battle() -> void:
	battle = CanvasLayer.new()
	battle.layer = 2
	add_child(battle)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	battle.add_child(root)

	var top := _panel()                       # what just happened, dice and all
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(top)
	log_label = RichTextLabel.new()
	log_label.scroll_following = true
	log_label.custom_minimum_size = Vector2(440, 50)
	log_label.add_theme_font_size_override("normal_font_size", 11)
	top.add_child(log_label)
	top.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 6)
	top.grow_horizontal = Control.GROW_DIRECTION_BOTH

	var bottom := HBoxContainer.new()
	bottom.add_theme_constant_override("separation", 6)
	root.add_child(bottom)
	bottom.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	bottom.offset_left = 8
	bottom.offset_right = -8
	bottom.offset_top = -100
	bottom.offset_bottom = -6

	var commands := _panel()
	bottom.add_child(commands)
	var grid_c := GridContainer.new()
	grid_c.columns = 2
	commands.add_child(grid_c)
	buttons = {
		"attack": _button("Attack", _act.bind("attack")),
		"tech": _button("Tech", _open_tech),
		"absorb": _button("Absorb", _act.bind("absorb")),
		"leave": _button("Run", _leave),
	}
	for b in buttons.values():
		grid_c.add_child(b)

	var stats := _panel()
	stats.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bottom.add_child(stats)
	var side_by_side := HBoxContainer.new()
	side_by_side.add_theme_constant_override("separation", 18)
	stats.add_child(side_by_side)
	var table := GridContainer.new()
	table.columns = 2
	table.add_theme_constant_override("h_separation", 16)
	table.add_theme_constant_override("v_separation", 0)
	side_by_side.add_child(table)
	party_label = _label("", 11)                # your allies' HP
	hero_button = _button("Halon", func(): _show_painting("res://art/halon.jpg" if cornered else "res://art/winged-blue-slime.webp"))
	hero_button.custom_minimum_size = Vector2(150, 30)
	hero_button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	hero_button.add_theme_font_size_override("font_size", 14)
	hero_bar = _bar(Color("4fc96a"))
	enemy_button = _button("", func(): _show_painting(""))     # tap a name to see its painting
	enemy_button.custom_minimum_size = Vector2(150, 30)
	enemy_button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	enemy_button.add_theme_font_size_override("font_size", 14)
	enemy_bar = _bar(Color("e0843a"))
	mana_label = _label("", 12)
	mana_bar = _bar(Color("4f9bff"))
	for n in [hero_button, hero_bar, mana_label, mana_bar, enemy_button, enemy_bar]:
		table.add_child(n)
	side_by_side.add_child(party_label)
	mana_label.visible = false
	mana_bar.visible = false
	party_label.visible = false
	tech_box = null
	portrait = null


## The Tech list, as in Chrono Trigger: Mana skills, then what you can do for an ally.
func _open_tech() -> void:
	if busy or not real:
		return
	var now: Dictionary = data["hero"]
	var rows := []
	for k in data.get("skills", []):
		rows.append(["%s    %d MP" % [k["name"], int(k["cost"])], bool(k["ready"]), _use_tech.bind("cast", k["id"], "")])
	for k in data.get("powers", []):
		var cost := []
		if int(k["bio"]) > 0:
			cost.append("%d Bio" % int(k["bio"]))
		if int(k["mana"]) > 0:
			cost.append("%d MP" % int(k["mana"]))
		var can := int(now["biomass"]) >= int(k["bio"]) and int(now.get("mana", 0)) >= int(k["mana"])
		var next := _use_tech.bind("support", k["id"], "") if k["id"] == "clone" else _pick_ally.bind(k)
		rows.append(["%s    %s" % [k["name"], "  ".join(PackedStringArray(cost))], can, next])
	if int(now.get("mana", 0)) < int(now.get("max_mana", 0)):
		rows.append(["Recover Mana  (Bio-Mass)", int(now["biomass"]) > 0, _use_tech.bind("recover_mana", "", "")])
	_tech_list(rows)


func _pick_ally(power: Dictionary) -> void:
	var rows := []
	for a in data.get("party", []):
		var has: bool = power["id"] in a["support"]
		rows.append(["%s on %s    HP %d/%d" % [power["name"], a["name"], int(a["hp"]), int(a["max_hp"])],
			int(a["hp"]) > 0 and not has, _use_tech.bind("support", power["id"], a["id"])])
	_tech_list(rows)


func _close_tech() -> void:
	if tech_box:
		tech_box.queue_free()
		tech_box = null


func _tech_list(rows: Array) -> void:
	_close_tech()
	tech_box = _panel()
	battle.get_child(0).add_child(tech_box)
	var column := VBoxContainer.new()
	tech_box.add_child(column)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.scroll_deadzone = 8
	scroll.custom_minimum_size = Vector2(300, minf(rows.size() * 34.0, 170.0))
	column.add_child(scroll)
	var list := VBoxContainer.new()
	list.add_theme_constant_override("separation", 2)
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(list)
	for row in rows:
		var b := _button(row[0], row[2])
		b.disabled = not row[1]
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.mouse_filter = Control.MOUSE_FILTER_PASS          # let a drag scroll the list
		list.add_child(b)
	column.add_child(_button("Back", _close_tech))
	tech_box.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_MINSIZE, 8)
	tech_box.grow_vertical = Control.GROW_DIRECTION_BEGIN


func _use_tech(what: String, id: String, ally: String) -> void:
	_close_tech()
	var extra := {}
	if id != "":
		extra["skill"] = id
	if ally != "":
		extra["to"] = ally
	_act(what, extra)


func _has_tech() -> bool:
	if not real:
		return false
	var h: Dictionary = data.get("hero", {})
	return not (data.get("skills", []).is_empty() and data.get("powers", []).is_empty()) \
		or int(h.get("mana", 0)) < int(h.get("max_mana", 0))


## Mana and the allies' HP, under Halon's.
func _show_reserves(r: Dictionary) -> void:
	var h: Dictionary = r["hero"]
	var most := int(h.get("max_mana", 0))
	mana_label.visible = most > 0
	mana_bar.visible = most > 0
	mana_label.text = "MP %d/%d" % [int(h.get("mana", 0)), most]
	mana_bar.max_value = max(most, 1)
	mana_bar.value = int(h.get("mana", 0))
	var names := []
	for a in r.get("party", []):
		names.append("%s %d/%d" % [a["name"], int(a["hp"]), int(a["max_hp"])])
	party_label.visible = not names.is_empty()
	party_label.text = "\n".join(PackedStringArray(names))


func _show_painting(path: String) -> void:
	var art: Texture2D = _art_for(foe["name"]) if path == "" else (load(path) if ResourceLoader.exists(path) else null)
	if art == null or portrait:
		return
	var close := Button.new()                  # the whole screen: tap to close
	close.focus_mode = Control.FOCUS_NONE
	var back := StyleBoxFlat.new()
	back.bg_color = Color(0.02, 0.03, 0.1, 0.95)
	for state in ["normal", "hover", "pressed"]:
		close.add_theme_stylebox_override(state, back)
	var pic := TextureRect.new()
	pic.texture = art
	pic.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	pic.mouse_filter = Control.MOUSE_FILTER_IGNORE
	close.add_child(pic)
	battle.add_child(close)
	close.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	pic.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 6)
	portrait = close
	close.pressed.connect(func():
		portrait = null
		close.queue_free())


func _set_buttons(attack: bool, absorb: bool, leave: bool) -> void:
	buttons["attack"].disabled = not attack
	buttons["tech"].disabled = not (attack and _has_tech())
	buttons["absorb"].disabled = not absorb
	buttons["leave"].disabled = not leave


func _act(what: String, extra := {}) -> void:
	if busy:
		return
	_close_tech()
	busy = true
	_set_buttons(false, false, false)
	var r
	if real:
		r = await _ask(what, {"foe": foe_id}.merged(extra))
		if not r is Dictionary:
			log_label.text = str(r) + "\nPress again, or Run."
			_set_buttons(last_status == "fight", last_status == "won", true)
			busy = false
			return
	else:
		r = _local(what)
	await _show(r, what)
	busy = false


## Show what the server (or the practice dice) said, blow by blow.
func _show(r: Dictionary, what: String) -> void:
	if real:
		data = r
	var status: String = r["status"]
	var hp := int(r["hero"]["hp"])
	var hurt := 0 if last_status == "" else int(hero_bar.value) - hp
	hero_bar.max_value = r["hero"]["max_hp"]
	var dealt := 0
	var foe_text := ""
	if r.has("enemy"):
		var left := int(r["enemy"]["hp"])
		enemy_bar.max_value = r["enemy"]["max_hp"]
		dealt = 0 if last_status == "" else int(enemy_bar.value) - left
		foe_text = "%s  %d/%d" % [r["enemy"].get("name", "Giant Ant"), left, int(r["enemy"]["max_hp"])]
		if last_status == "":
			enemy_bar.value = left
	if last_status == "":
		hero_bar.value = hp
		hero_button.text = "Halon  HP %d/%d" % [hp, int(r["hero"]["max_hp"])]
	log_label.text = "\n".join(PackedStringArray(r["lines"]))
	var before := last_status
	var cast := what == "cast" and int(r["hero"].get("mana", 0)) < int(mana_bar.value)
	_show_reserves(r)
	last_status = status
	var sprite: Sprite2D = foe["sprite"]

	if what == "attack":
		# when Halon misses, the damage is an ally's doing: show it on their blow
		var missed := friends.size() > 0 and (r["lines"] as Array).any(func(l): return "You:" in String(l) and "MISS" in String(l))
		await _slam(0 if missed else dealt)
		await _friends_strike(r["lines"], dealt if missed else 0)
	elif cast:
		await _cast(dealt)
		await _friends_strike(r["lines"], 0)
	if r.has("enemy"):
		enemy_bar.value = r["enemy"]["hp"]
		enemy_button.text = foe_text
	if status in ["won", "lost"] or (status == "fight" and (what == "attack" or cast or hurt > 0)):
		if status != "won":
			await _strike_back(hurt)
	hero_bar.value = hp
	hero_button.text = "Halon  HP %d/%d" % [hp, int(r["hero"]["max_hp"])]
	_set_mood(r["hero"])

	if status == "won" and before != "won":
		foe["alive"] = false
		sprite.flip_v = true
		sprite.modulate = Color(0.45, 0.45, 0.5)
		sprite.scale.y = 1.0
	elif status == "absorbed":
		await _swallow()
		_stand(hero, _slime("happy"))
	if status == "lost":
		_stand(hero, _slime("splat"))
		acting = true
		hero.modulate = Color(1, 1, 1, 0.3)
	_set_buttons(status == "fight", status == "won", true)
	buttons["leave"].text = "Run" if status == "fight" else "Back"


## Halon leaps on the creature and hops back.
func _slam(dealt: int) -> void:
	acting = true
	var at: Vector2 = foe["node"].position
	var side := signf(fight_spot.x - at.x)
	var hit := at + Vector2(side * foe["sprite"].texture.get_width() * 0.3, 2)
	_stand(hero, _slime("leap"))
	var t := create_tween()
	t.tween_property(hero, "position", (fight_spot + hit) / 2.0 + Vector2(0, -26), 0.12)
	t.tween_property(hero, "position", hit, 0.1)
	await t.finished
	_stand(hero, _slime("splat"))
	if dealt > 0:
		_spark(at + Vector2(0, -foe["sprite"].texture.get_height() * 0.5))
		_blink(foe["sprite"], Color(5, 5, 5))
		_number(at + Vector2(0, -foe["sprite"].texture.get_height()), str(dealt), Color.WHITE)
	else:
		_number(at + Vector2(0, -foe["sprite"].texture.get_height()), "miss", Color("c8cce8"))
	await get_tree().create_timer(0.16).timeout
	_stand(hero, _slime("leap"))
	t = create_tween()
	t.tween_property(hero, "position", (fight_spot + hit) / 2.0 + Vector2(0, -14), 0.11)
	t.tween_property(hero, "position", fight_spot, 0.11)
	await t.finished
	acting = false


## A Mana skill: Halon gathers himself and it lands on the creature.
func _cast(dealt: int) -> void:
	acting = true
	_stand(hero, _slime("leap"))
	_blink(hero, Color(0.8, 1.6, 4.0))
	await get_tree().create_timer(0.25).timeout
	var at: Vector2 = foe["node"].position
	_spark(at + Vector2(0, -foe["sprite"].texture.get_height() * 0.5))
	_blink(foe["sprite"], Color(1.5, 3.0, 6.0))
	if dealt > 0:
		_number(at + Vector2(0, -foe["sprite"].texture.get_height()), str(dealt), Color("9fd4ff"))
	await get_tree().create_timer(0.3).timeout
	_stand(hero, _slime("idle0"))
	acting = false


## The creature's turn.
func _strike_back(hurt: int) -> void:
	await get_tree().create_timer(0.18).timeout
	acting = true
	var node: Node2D = foe["node"]
	var home := node.position
	var side := signf(fight_spot.x - home.x)
	var t := create_tween()
	t.tween_property(node, "position", home - Vector2(side * 7, 0), 0.14)
	t.tween_property(node, "position", fight_spot - Vector2(side * foe["sprite"].texture.get_width() * 0.45, 0), 0.1)
	await t.finished
	if hurt > 0:
		_stand(hero, _slime("hurt"))
		_blink(hero, Color(3, 0.6, 0.6))
		_number(fight_spot + Vector2(0, -20), str(hurt), Color("ff7a6e"))
	else:
		_number(fight_spot + Vector2(0, -20), "miss", Color("c8cce8"))
	t = create_tween()
	t.tween_property(node, "position", home, 0.2)
	await t.finished
	await get_tree().create_timer(0.1).timeout
	acting = false


## Absorb: the creature breaks into motes that stream into Halon.
func _swallow() -> void:
	acting = true
	var sprite: Sprite2D = foe["sprite"]
	var from: Vector2 = foe["node"].position + Vector2(0, -sprite.texture.get_height() * 0.4)
	var rng := RandomNumberGenerator.new()
	for i in 28:
		var dot := ColorRect.new()
		dot.color = Color("a0e0ff") if i % 3 else Color("eaffff")
		dot.size = Vector2(2, 2)
		dot.z_index = 6
		dot.position = from + Vector2(rng.randf_range(-22, 22), rng.randf_range(-16, 14))
		world.add_child(dot)
		var t := create_tween()
		t.tween_property(dot, "position", fight_spot + Vector2(0, -9), rng.randf_range(0.35, 0.8)).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
		t.tween_callback(dot.queue_free)
	var fade := create_tween()
	fade.tween_property(sprite, "modulate:a", 0.0, 0.7)
	var grow := create_tween()
	grow.tween_property(hero, "scale", Vector2(1.3, 1.3), 0.45)
	grow.tween_property(hero, "scale", Vector2.ONE, 0.3)
	await get_tree().create_timer(0.85).timeout
	happy_until = walk_time + 5.0
	cornered = false if not real else cornered
	foe["node"].visible = false
	foe["alive"] = false
	acting = false


func _spark(at: Vector2) -> void:
	for i in 9:
		var ray := Line2D.new()
		var d := Vector2.from_angle(i * TAU / 9.0)
		ray.points = PackedVector2Array([d * 5, d * 12])
		ray.width = 2
		ray.default_color = Color.WHITE if i % 2 else Color("ffd65a")
		ray.position = at
		ray.z_index = 6
		world.add_child(ray)
		var t := create_tween()
		t.tween_property(ray, "position", at + d * 14, 0.22)
		t.tween_callback(ray.queue_free)


func _number(at: Vector2, text: String, color: Color) -> void:
	var l := _label(text, 22 if text.is_valid_int() else 14)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 6)
	l.scale = Vector2.ONE / zoom * 1.5
	l.z_index = 8
	world.add_child(l)
	l.position = at - Vector2(l.get_minimum_size().x * 0.4, 8)
	var t := create_tween()
	t.tween_property(l, "position:y", l.position.y - 14, 0.18)
	t.tween_property(l, "position:y", l.position.y - 6, 0.14)
	t.tween_interval(0.4)
	t.tween_callback(l.queue_free)


func _blink(node: CanvasItem, color: Color) -> void:
	var base := node.modulate
	var t := create_tween()
	for i in 2:
		t.tween_property(node, "modulate", color, 0.06)
		t.tween_property(node, "modulate", base, 0.06)


func _leave() -> void:
	if busy:
		return
	var lost := last_status == "lost"
	var won := last_status == "won" or last_status == "absorbed"
	battle.queue_free()
	menu_layer.visible = true
	mode = "map"
	acting = false
	hero.modulate = Color.WHITE
	hero.scale = Vector2.ONE
	camera.limit_bottom = grid.size() * TILE
	if real:
		skip_foe = "" if lost else foe_id
		_show_place(data, "")          # after a death this is the Spawn Pool
		return
	foe["node"].queue_free()
	ant_marker.visible = ant_alive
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
