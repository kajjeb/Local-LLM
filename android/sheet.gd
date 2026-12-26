extends CanvasLayer
## The menu, in the manner of Chrono Trigger: the party on the left with faces and
## HP, the commands on the right. Each command opens its own window. It reads GET
## /api/state and spends through the browser page's own routes, so the server does
## all the rules. Anything that spends or can't be undone asks twice.

const PAGES := ["Status", "Tech", "Evolve", "Items", "Quests", "Map"]
const WorldMap := preload("res://world_map.gd")

var app                         # main.gd: windows, buttons and the server
var sheet := {}                 # the last /api/state
var page := ""                  # "" = the party; else one of PAGES
var pending := ""               # the button waiting for its second tap
var busy := false

var note: Label
var purse: Label
var commands := {}
var scroll: ScrollContainer
var list: VBoxContainer


func _init(main) -> void:
	app = main
	layer = 3


func _ready() -> void:
	var back := ColorRect.new()
	back.color = Color("060a1e")
	back.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(back)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 6)
	add_child(row)

	var left := VBoxContainer.new()
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(left)
	note = app._label("", 13)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	note.add_theme_color_override("font_color", Color("ffd479"))
	left.add_child(note)
	var frame: PanelContainer = app._panel()
	frame.size_flags_vertical = Control.SIZE_EXPAND_FILL
	left.add_child(frame)
	scroll = ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.scroll_deadzone = 8
	frame.add_child(scroll)
	list = VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 6)
	scroll.add_child(list)

	var right := VBoxContainer.new()
	right.add_theme_constant_override("separation", 6)
	row.add_child(right)
	var box: PanelContainer = app._panel()
	right.add_child(box)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 0)
	box.add_child(column)
	for name in PAGES + ["Games", "Link", "Close"]:
		var b: Button = app._button(name, _command.bind(name))
		b.flat = true
		b.custom_minimum_size = Vector2(118, 30)
		for state in ["normal", "hover", "pressed"]:     # no frame of their own: the window is it
			b.add_theme_stylebox_override(state, StyleBoxEmpty.new())
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		commands[name] = b
		column.add_child(b)
	var money: PanelContainer = app._panel()
	money.size_flags_vertical = Control.SIZE_EXPAND_FILL
	right.add_child(money)
	purse = app._label("", 12)
	money.add_child(purse)
	visible = false


func open() -> void:
	visible = true
	page = ""
	pending = ""
	sheet = {}
	_draw()
	note.text = "Loading..."
	await _load("/api/state", {})


func close() -> void:
	visible = false
	app.sheet_closed()


func _command(name: String) -> void:
	match name:
		"Close":
			close()
		"Games":
			visible = false
			app._open_games()
		"Link":
			visible = false
			app._open_link()
		_:
			page = "" if page == name else name        # tap again: back to the party
			pending = ""
			note.text = ""
			scroll.scroll_vertical = 0
			scroll.scroll_horizontal = 0
			_draw()


func _load(route: String, body: Dictionary) -> void:
	if busy:
		return
	busy = true
	var r = await app._request(route, body)
	busy = false
	if not r is Dictionary:
		note.text = str(r)
		return
	if not r.has("player"):
		note.text = str(r.get("error", "The server sent an answer the app doesn't understand."))
		return
	sheet = r
	note.text = _said(r)
	_draw()


## What the server said about the choice just made.
func _said(r: Dictionary) -> String:
	for key in ["evolve", "raise", "adapt", "fuse", "step"]:
		if not r.has(key):
			continue
		var x: Dictionary = r[key]
		if x.has("error"):
			return str(x["error"])
		match key:
			"evolve":
				var text := "%s is now rank %d." % [_nice(str(x.get("evolved", ""))), int(x.get("rank", 0))]
				if x.get("qualitative_trait"):
					text += " New trait: %s" % x["qualitative_trait"]
				return text
			"raise":
				return "Ability raised."
			"fuse":
				return "Fused."
			"adapt":
				return "Done."
			"step":
				if x.has("success") and not x["success"]:
					return "The step failed this time (%s). Rest in a safe place, then try again." % x.get("fortitude_save", "")
				return "%s: %s" % [x.get("step", x.get("form", "")), x.get("gains", "")]
	return ""


func _nice(id: String) -> String:
	return id.replace("_", " ").capitalize()


func _text(t: String, size := 13, color := Color.WHITE) -> Label:
	var l: Label = app._label(t, size)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.add_theme_color_override("font_color", color)
	list.add_child(l)
	return l


func _head(t: String) -> void:
	_text(t, 16, Color("ffd479"))


## A line of text with a button that needs two taps: the first one asks "Sure?".
func _choice(text: String, label: String, key: String, route: String, body: Dictionary, can := true) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	list.add_child(row)
	var l: Label = app._label(text, 13)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(l)
	var b: Button = app._button("Sure?" if pending == key else label, _tap.bind(key, route, body))
	b.name = key.validate_node_name()
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	b.mouse_filter = Control.MOUSE_FILTER_PASS        # a finger that drags from a button still scrolls
	b.disabled = not can
	row.add_child(b)


func _tap(key: String, route: String, body: Dictionary) -> void:
	if busy:
		return
	if pending != key:
		pending = key
		note.text = "Tap Sure? to confirm."
		_draw()
		return
	pending = ""
	_load(route, body)


func _draw() -> void:
	for old in list.get_children():
		list.remove_child(old)
		old.queue_free()
	for name in commands:                     # the pointer of the old menus
		var mark := " !" if _waiting(name) else ""
		commands[name].text = ("▶ " if name == page else "    ") + name + mark
		commands[name].add_theme_color_override("font_color", Color("ffd479") if name == page else Color.WHITE)
	purse.text = ""
	scroll.horizontal_scroll_mode = (ScrollContainer.SCROLL_MODE_AUTO if page == "Map"
		else ScrollContainer.SCROLL_MODE_DISABLED)
	if sheet.is_empty():
		return
	var p: Dictionary = sheet["player"]
	purse.text = "Bio-Mass  %d\nCopper  %d" % [int(p["biomass"]), int(sheet["coins"])]
	match page:
		"":
			_party()
		"Status":
			_status()
		"Tech":
			_tech()
		"Evolve":
			_evolutions()
		"Items":
			_items()
		"Quests":
			_quests()
		"Map":
			_map()


## Is there a choice waiting behind this command?
func _waiting(name: String) -> bool:
	if sheet.is_empty():
		return false
	if name == "Status":
		return int(sheet["player"].get("ability_points", 0)) > 0 or sheet["class_steps"].any(func(s): return s["available"] and not s["taken"])
	if name == "Evolve":
		return not sheet["offers"].is_empty() or sheet["fusions"].any(func(f): return f["ready"])
	if name == "Quests":
		return sheet.get("quest_log", []).any(func(q): return q["ready"])
	return false


func _face(name: String) -> TextureRect:
	var art := TextureRect.new()
	art.custom_minimum_size = Vector2(56, 56)
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	var path := "res://art/sprites/%s.png" % name
	if ResourceLoader.exists(path):
		art.texture = load(path)
	elif name == "face-halon":
		art.texture = app._pic("slime-idle0")
	if name == "face-halon" and int(sheet["player"]["hp"]) * 3 > int(sheet["player"]["max_hp"]):
		art.texture = app._pic("slime-idle0")           # cute until he is cornered
	return art


func _member(face: String, name: String, lines: Array, bars: Array) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	list.add_child(row)
	row.add_child(_face(face))
	var words := VBoxContainer.new()
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_theme_constant_override("separation", 0)
	row.add_child(words)
	var title: Label = app._label(name, 15)
	title.add_theme_color_override("font_color", Color("ffd479"))
	words.add_child(title)
	for t in lines:
		words.add_child(app._label(t, 12))
	var meters := GridContainer.new()
	meters.columns = 2
	row.add_child(meters)
	for m in bars:                              # [text, now, max, colour]
		meters.add_child(app._label(m[0], 13))
		var bar: ProgressBar = app._bar(m[3])
		bar.custom_minimum_size = Vector2(90, 8)
		bar.max_value = max(m[2], 1)
		bar.value = m[1]
		meters.add_child(bar)


func _party() -> void:
	var p: Dictionary = sheet["player"]
	var m: Dictionary = sheet["summary"]
	var mana: Dictionary = sheet.get("mana", {})
	var bars := [["HP %d/%d" % [int(p["hp"]), int(p["max_hp"])], p["hp"], p["max_hp"], Color("4fc96a")]]
	if int(mana.get("max", 0)) > 0:
		bars.append(["MP %d/%d" % [int(mana["now"]), int(mana["max"])], mana["now"], mana["max"], Color("4f9bff")])
	_member("face-halon", str(p["name"]), ["Lv %d  %s" % [int(p["level"]), p["cls"]["name"]],
		"XP %d / %d" % [int(p["xp"]), int(m["next_level_at"])]], bars)
	for a in sheet["allies"]:
		var n: String = a["name"]
		var hp: Array = []
		if a.has("hp") and a.has("max_hp"):
			hp = [["HP %d/%d" % [int(a["hp"]), int(a["max_hp"])], a["hp"], a["max_hp"], Color("4fc96a")]]
		_member("face-" + n.to_lower(), n, ["Attack %+d   damage %s" % [int(a["attack"]), a["damage"]]], hp)


func _tech() -> void:
	var mana: Dictionary = sheet.get("mana", {})
	_head("Halon")
	if int(mana.get("max", 0)) == 0:
		_text("No Mana yet: a Magic Core comes from your first Mana Stone.")
	else:
		_text("MP %d/%d" % [int(mana["now"]), int(mana["max"])])
		for k in mana.get("skills", []):
			_text("%s   %s MP%s" % [k.get("name", ""), str(int(k.get("cost", 0))),
				("\n  " + str(k["text"])) if k.has("text") else ""])
	for a in sheet["allies"]:
		_head(str(a["name"]))
		if a["abilities"].is_empty():
			_text("No abilities yet.")
		for t in a["abilities"]:
			_text(str(t))
		for t in a["later"]:
			_text(str(t), 12, Color("9aa0c8"))


func _status() -> void:
	var p: Dictionary = sheet["player"]
	var m: Dictionary = sheet["summary"]
	_head("%s, level %d %s" % [p["name"], int(p["level"]), p["cls"]["name"]])
	_text(str(p["race"]))
	_text("HP %d/%d    AC %d    XP %d/%d    Bio-Mass %d" % [int(p["hp"]), int(p["max_hp"]), int(m["ac"]),
		int(p["xp"]), int(m["next_level_at"]), int(p["biomass"])])
	_text("Melee: %s" % m["attack"])
	var saves := []
	for s in m["saves"]:
		saves.append("%s %+d" % [_nice(s), int(m["saves"][s])])
	_text("Saves: " + ",  ".join(PackedStringArray(saves)))

	_head("Abilities")
	var points := int(p.get("ability_points", 0))
	if points > 0:
		_text("%d ability point(s) to spend." % points)
	for a in p["abilities"]:
		var v := int(p["abilities"][a])
		var line := "%s  %d  (%+d)" % [a, v, floori((v - 10) / 2.0)]
		if points > 0:
			_choice(line, "+1", "raise " + a, "/api/raise", {"ability": a})
		else:
			_text(line)

	if sheet["regen"]["have"]:
		_head("Regeneration")
		var on: bool = sheet["regen"]["on"]
		_choice("On: 1 Bio-Mass per fight round" if on else "Off", "Turn off" if on else "Turn on",
			"regen", "/api/regen", {"regen": "off" if on else "on"})

	for s in sheet["class_steps"]:
		if s["taken"]:
			_head("%s (level %d): taken" % [s["name"], int(s["level"])])
			if s["needs_form"]:
				for f in s["forms"]:
					_choice("%s: %s" % [f["name"], f["text"]], "Choose", "form " + f["id"], "/api/step",
						{"choose": true, "form": f["id"]})
		elif s["available"]:
			_head("%s is ready" % s["name"])
			_text("%s\nRace: %s\nClass: %s\nCosts %d Bio-Mass and a Fortitude save, about %d%% risk of failing. Failing loses a quarter of your Bio-Mass." % [
				s["text"], s["race"], s["class"], int(s["cost"]), int(s["risk_percent"])])
			var can := int(p["biomass"]) >= int(s["cost"])
			if s["forms"].is_empty():
				_choice("Take the step", "Take", "step", "/api/step", {"form": ""}, can)
			else:
				for f in s["forms"]:
					_choice("%s: %s" % [f["name"], f["text"]], "Take", "step " + f["id"], "/api/step",
						{"form": f["id"]}, can)
	if not p["traits"].is_empty():
		_head("Traits")
		for t in p["traits"]:
			_text("%s: %s" % [t["name"], t["text"]])


func _evolutions() -> void:
	var p: Dictionary = sheet["player"]
	var bio := int(p["biomass"])
	_text("You have %d Bio-Mass." % bio, 15)

	if not sheet["offers"].is_empty():
		_head("Adaptations offered")
		for o in sheet["offers"]:
			_choice("%s: %s. Costs %d." % [o["name"], o["text"], int(o["cost"])], "Adapt", "adapt " + o["id"],
				"/api/adapt", {"offer": o["id"]}, bio >= int(o["cost"]))
			_choice("Not this one", "Dismiss", "dismiss " + o["id"], "/api/adapt", {"offer": o["id"], "dismiss": true})

	for f in sheet["fusions"]:
		if f["ready"]:
			_head("Fusion ready")
			_choice("%s: %s. Costs %d. %s" % [_nice(f["id"]), f["text"], int(f["cost"]), f["result"]], "Fuse",
				"fuse " + f["id"], "/api/fuse", {"fusion": f["id"]})

	var all: Array = sheet["evolutions"]
	_head("Yours")
	var mine := all.filter(func(e): return e["owned"])
	if mine.is_empty():
		_text("None yet. Defeat and absorb creatures.")
	for e in mine:
		_evolution(e, bio)
	_head("Others")
	var others := all.filter(func(e): return not e["owned"])
	others.sort_custom(func(a, b): return a["cost"] < b["cost"])
	for e in others:
		_evolution(e, bio)


func _evolution(e: Dictionary, bio: int) -> void:
	var rank := int(e["rank"])
	var text := "%s%s: %s" % [_nice(e["id"]), "  (rank %d)" % rank if rank else "", e["text"]]
	for r in e["qualitative"]:
		text += "\n  Rank %s trait: %s%s" % [r, e["qualitative"][r], " (have it)" if rank >= int(r) else ""]
	_choice(text, "Buy %d" % int(e["cost"]), "evolve " + e["id"], "/api/evolve", {"evolution": e["id"]},
		bio >= int(e["cost"]))


func _quests() -> void:
	var log: Array = sheet.get("quest_log", [])
	var active := log.filter(func(q): return q["status"] == "active")
	_head("On the go")
	if active.is_empty():
		_text("Nothing. Look for people with a ! over their head.")
	for q in active:
		_text("%s%s" % [q["name"], "  -  ready to hand in" if q["ready"] else ""], 15,
			Color("ffd479") if q["ready"] else Color.WHITE)
		_text("For %s, at %s\n%s" % [q["giver"], q.get("where", "?"), "\n".join(PackedStringArray(q["goals"]))], 12,
			Color("c8cce8"))
	var done := log.filter(func(q): return q["status"] == "done")
	if not done.is_empty():
		_head("Done")
		for q in done:
			_text(q["name"], 12, Color("9aa0c8"))


func _map() -> void:
	note.text = "! quest   ? hand in   $ shop   red ring: danger"    # outside the scroll: it stays
	var map := WorldMap.new()
	list.add_child(map)
	map.setup(sheet.get("map", []), app._pic("slime-idle0"))
	await get_tree().process_frame            # sizes are known a frame later
	await get_tree().process_frame
	if is_instance_valid(map) and page == "Map":
		var view := scroll.size
		scroll.scroll_horizontal = int(map.position.x + map.here.x - view.x / 2)
		scroll.scroll_vertical = int(map.position.y + map.here.y - view.y / 2)


func _items() -> void:
	var inv: Dictionary = sheet["inventory"]
	_text("Load: %s, %s of %s lb." % [inv["load"]["category"],
		str(inv["load"]["weight"]), str(inv["load"]["heavy_max"])], 15)
	if inv["items"].is_empty():
		_text("You carry nothing.")
	for i in inv["items"]:
		var n := int(i["count"])
		_text("%s%s: %s" % [i["name"], " x%d" % n if n > 1 else "", i["text"]])
