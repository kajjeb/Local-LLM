extends Control
## The world map: every place Halon knows about, joined by its paths. The server sends
## it (rpg_map.py) from the save, so there are no spoilers. Halon sits where he is;
## "!" is a quest to take, "?" one to hand in, a diamond a quest goal, "$" a shop.

const CELL := Vector2(84, 58)
const EDGE := Vector2(46, 24)

var places: Array = []
var halon: Texture2D
var here := Vector2.ZERO        # where Halon's place is drawn, for scrolling to it


func setup(known: Array, face: Texture2D) -> void:
	places = known
	halon = face
	mouse_filter = Control.MOUSE_FILTER_PASS      # a finger dragging on the map scrolls it
	if places.is_empty():
		return
	var low := Vector2(INF, INF)
	var high := Vector2(-INF, -INF)
	for p in places:
		var at := Vector2(p["pos"][0], p["pos"][1])
		low = low.min(at)
		high = high.max(at)
	for p in places:
		p["at"] = (Vector2(p["pos"][0], p["pos"][1]) - low) * CELL + EDGE
		if p["here"]:
			here = p["at"]
	custom_minimum_size = (high - low) * CELL + EDGE * 2 + Vector2(0, 8)
	queue_redraw()


func _draw() -> void:
	var by := {}
	for p in places:
		by[p["id"]] = p
	for p in places:
		for other in p["links"]:
			if by.has(other):
				draw_line(p["at"], by[other]["at"], Color("7a80ad"), 2.0)
	var font := get_theme_default_font()
	for p in places:
		var at: Vector2 = p["at"]
		var fill := Color("4fc96a") if p["safe"] else Color("d9a066")
		if not p["visited"]:
			fill = Color("3a3f66")
		if p["locked"]:
			fill = Color("23263c")
		draw_circle(at, 9, fill)
		draw_arc(at, 9, 0, TAU, 24, Color("ff5d5d") if p["boss"] or p["players"] else Color("d8dcf5"), 2.0)
		if p["here"] and halon:
			draw_texture_rect(halon, Rect2(at - Vector2(15, 22), Vector2(30, 30)), false)
		var name: String = p["name"]
		var color := Color("ffd479") if p["here"] else Color.WHITE
		draw_string(font, at + Vector2(-CELL.x / 2, 21), name, HORIZONTAL_ALIGNMENT_CENTER, CELL.x, _size(font, name), color)
		var mark := at + (Vector2(16, -8) if p["here"] else Vector2(10, -6))    # clear of Halon
		var quests: Dictionary = p["quests"]
		for kind in [["turn_in", "?"], ["offer", "!"]]:
			if quests.has(kind[0]):
				draw_string(font, mark, kind[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("ffd479"))
				mark.x += 8
		if quests.has("target"):
			var c := mark + Vector2(4, -5)
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -5), c + Vector2(4, 0), c + Vector2(0, 5), c + Vector2(-4, 0)]), Color("ff9d4d"))
		if p["shop"]:
			draw_string(font, at + Vector2(-18, -5), "$", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color("9be08a"))


## Long names are written smaller so they don't run into the next place.
func _size(font: Font, name: String) -> int:
	var size := 10
	while size > 7 and font.get_string_size(name, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > CELL.x - 2:
		size -= 1
	return size
