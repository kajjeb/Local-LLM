extends CanvasLayer
## The character sheet: the same numbers and choices as the browser's sheet.
## It reads GET /api/state and spends through the browser page's own routes, so the
## server does all the rules. Anything that spends or can't be undone asks twice.

const TABS := ["Stats", "Evolutions", "Skills", "Items"]

var app                         # main.gd: windows, buttons and the server
var sheet := {}                 # the last /api/state
var tab := "Stats"
var pending := ""               # the button waiting for its second tap
var busy := false

var note: Label
var tab_buttons := {}
var scroll: ScrollContainer
var list: VBoxContainer


func _init(main) -> void:
	app = main
	layer = 3


func _ready() -> void:
	var back := ColorRect.new()
	back.color = Color("080b22")
	back.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(back)
	var column := VBoxContainer.new()
	column.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 8)
	add_child(column)

	var top := HBoxContainer.new()
	column.add_child(top)
	for t in TABS:
		var b: Button = app._button(t, _show_tab.bind(t))
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tab_buttons[t] = b
		top.add_child(b)
	top.add_child(app._button("Close", close))

	note = app._label("", 13)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	note.add_theme_color_override("font_color", Color("ffd479"))
	column.add_child(note)

	var frame: PanelContainer = app._panel()
	frame.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_child(frame)
	scroll = ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.scroll_deadzone = 8
	frame.add_child(scroll)
	list = VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 6)
	scroll.add_child(list)
	visible = false


func open() -> void:
	visible = true
	tab = "Stats"
	pending = ""
	sheet = {}
	_draw()
	note.text = "Loading..."
	await _load("/api/state", {})


func close() -> void:
	visible = false
	app.sheet_closed()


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
	for key in ["evolve", "train", "raise", "adapt", "fuse", "step"]:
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
			"train":
				return "Skill raised."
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


func _show_tab(t: String) -> void:
	tab = t
	pending = ""
	note.text = ""
	_draw()
	scroll.scroll_vertical = 0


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
	for t in tab_buttons:
		tab_buttons[t].modulate = Color("ffd479") if t == tab else Color.WHITE
	if sheet.is_empty():
		return
	match tab:
		"Stats":
			_stats()
		"Evolutions":
			_evolutions()
		"Skills":
			_skills()
		"Items":
			_items()


func _stats() -> void:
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

	if not sheet["allies"].is_empty():
		_head("Allies")
		for a in sheet["allies"]:
			_text("%s: attack %+d, damage %s. %s" % [a["name"], int(a["attack"]), a["damage"],
				", ".join(PackedStringArray(a["abilities"]))])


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
	if not sheet["player"]["traits"].is_empty():
		_head("Traits")
		for t in sheet["player"]["traits"]:
			_text("%s: %s" % [t["name"], t["text"]])


func _evolution(e: Dictionary, bio: int) -> void:
	var rank := int(e["rank"])
	var text := "%s%s: %s" % [_nice(e["id"]), "  (rank %d)" % rank if rank else "", e["text"]]
	for r in e["qualitative"]:
		text += "\n  Rank %s trait: %s%s" % [r, e["qualitative"][r], " (have it)" if rank >= int(r) else ""]
	_choice(text, "Buy %d" % int(e["cost"]), "evolve " + e["id"], "/api/evolve", {"evolution": e["id"]},
		bio >= int(e["cost"]))


func _skills() -> void:
	var bio := int(sheet["player"]["biomass"])
	_text("You have %d Bio-Mass. * marks a class skill." % bio, 15)
	for k in sheet["skills"]:
		var untrained: bool = k["trained_only"] and int(k["ranks"]) < 1
		var total := "-" if untrained else "%+d" % int(k["total"])
		_choice("%s%s  %s   (%s, ranks %d)" % ["* " if k["class_skill"] else "", k["name"], total, k["ability"],
			int(k["ranks"])], "Buy %d" % int(k["cost"]), "train " + k["name"], "/api/train", {"skill": k["name"]},
			bio >= int(k["cost"]))


func _items() -> void:
	var inv: Dictionary = sheet["inventory"]
	_text("Coins: %d copper.   Load: %s, %s of %s lb." % [int(sheet["coins"]), inv["load"]["category"],
		str(inv["load"]["weight"]), str(inv["load"]["heavy_max"])], 15)
	if inv["items"].is_empty():
		_text("You carry nothing.")
	for i in inv["items"]:
		var n := int(i["count"])
		_text("%s%s: %s" % [i["name"], " x%d" % n if n > 1 else "", i["text"]])
