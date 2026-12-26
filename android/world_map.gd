extends Control
## The world map: the painted land (style/worldmap.py) with every place Halon knows on
## it. The server sends the places (rpg_map.py) from the save; the rest of the land stays
## under mist. "!" is a quest to take, "?" one to hand in, a diamond a quest goal,
## "$" a shop, a red ring danger.

const SIZE := Vector2(960, 640)
const LABEL := 82.0

# Where each place sits on the painting, and what it looks like.
const SPOTS := {
	"spawn_pool": [80, 372, "pool"], "mossy_path": [158, 350, "clearing"], "wolf_hollow": [140, 432, "cave"],
	"fox_clearing": [240, 362, "clearing"], "bear_ridge": [228, 458, "cave"], "goblin_trail": [320, 336, "clearing"],
	"chameleon_grove": [322, 430, "clearing"], "serpent_crevice": [400, 488, "cave"],
	"meeting_clearing": [402, 312, "clearing"], "swamp_edge": [380, 232, "clearing"], "kroak_village": [290, 176, "village"],
	"thalendor_gate": [492, 318, "gate"], "great_bazaar": [500, 408, "market"], "yrneha_tower": [578, 376, "tower"],
	"broken_sun_hall": [668, 426, "mansion"], "aethelgard_gate": [500, 548, "city"],
	"mythlorien_depths": [602, 288, "clearing"], "clover_meadow": [562, 214, "clearing"],
	"ironshell_flats": [528, 140, "clearing"], "falcon_ridge": [592, 76, "clearing"], "eagle_camp": [678, 354, "camp"],
	"beetle_tree_gate": [684, 270, "beetletree"], "beetle_floor_1": [662, 208, "cave"],
	"beetle_floor_2": [690, 154, "cave"], "queen_chamber": [714, 100, "cave"], "guild_base": [766, 268, "basetree"],
	"cave_of_whispers": [770, 200, "cave"], "web_heart": [796, 134, "web"], "sealed_temple": [792, 70, "temple"],
	"root_cave": [846, 312, "cave"], "rot_hall": [884, 250, "cave"], "root_gallery": [868, 182, "cave"],
	"guardian_hall": [890, 108, "cave"],
}

var places: Array = []
var halon: Texture2D
var here := Vector2.ZERO        # where Halon's place is drawn, for scrolling to it
var land: Texture2D = load("res://gfx/worldmap.png")
var mist: Texture2D
var icons := {}


func setup(known: Array, face: Texture2D) -> void:
	places = known
	halon = face
	mouse_filter = Control.MOUSE_FILTER_PASS      # a finger dragging on the map scrolls it
	custom_minimum_size = SIZE
	for p in places:
		var id := str(p["id"])
		var spot: Array = SPOTS.get(id, _frontier(id))
		p["at"] = Vector2(spot[0], spot[1])
		p["icon"] = spot[2]
		if not icons.has(spot[2]):
			icons[spot[2]] = load("res://gfx/map_%s.png" % spot[2])
		if p["here"]:
			here = p["at"]
	mist = _mist()
	queue_redraw()


## The lands past the story are built as Halon goes (rpg_frontier.py): one row each,
## in the open country to the south-east.
func _frontier(id: String) -> Array:
	var zone := int(id.get_slice("_", 0).trim_prefix("z"))
	var part := ["camp", "wilds", "deeps", "lair"].find(id.get_slice("_", 1))
	var at := Vector2(646 + maxi(part, 0) * 84, 480 + (maxi(zone, 1) - 1) % 4 * 44)
	return [at.x, at.y, ["camp", "clearing", "clearing", "cave"][maxi(part, 0)]]


func _mist() -> Texture2D:
	const STEP := 4
	var img := Image.create(int(SIZE.x) / STEP, int(SIZE.y) / STEP, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.07, 0.09, 0.2, 0.78))
	for p in places:
		var c: Vector2 = p["at"] / STEP
		for y in range(maxi(0, int(c.y) - 30), mini(img.get_height(), int(c.y) + 30)):
			for x in range(maxi(0, int(c.x) - 30), mini(img.get_width(), int(c.x) + 30)):
				var a := clampf((Vector2(x, y).distance_to(c) - 17.0) / 13.0, 0.0, 1.0) * 0.78
				var old := img.get_pixel(x, y)
				if a < old.a:
					old.a = a
					img.set_pixel(x, y, old)
	return ImageTexture.create_from_image(img)


func _draw() -> void:
	draw_texture(land, Vector2.ZERO)
	draw_texture_rect(mist, Rect2(Vector2.ZERO, SIZE), false)
	var by := {}
	for p in places:
		by[p["id"]] = p
	for p in places:                                      # the roads
		for other in p["links"]:
			if by.has(other) and (str(p["id"]) < str(other) or not by[other]["links"].has(p["id"])):
				draw_dashed_line(p["at"], by[other]["at"], Color("3c2c20"), 4.0, 7.0)
				draw_dashed_line(p["at"], by[other]["at"], Color("f0d99a"), 2.0, 7.0)
	var font := get_theme_default_font()
	for region in [["Mythlorien Forest", Vector2(800, 392), "mythlorien_depths"],
			["Thalendor", Vector2(530, 262), "thalendor_gate"], ["Kroak Swamp", Vector2(258, 232), "swamp_edge"]]:
		if by.has(region[2]):
			_write(font, region[1], region[0], 200, 16, Color("cfe8c0"))
	for p in places:
		var at: Vector2 = p["at"]
		var icon: Texture2D = icons[p["icon"]]
		var half := icon.get_size() / 2
		if p["boss"] or p["players"]:
			draw_arc(at, half.x + 1, 0, TAU, 32, Color("ff5d5d"), 2.0)
		var tint := Color.WHITE
		if p["locked"]:
			tint = Color(0.45, 0.45, 0.55)
		elif not p["visited"]:
			tint = Color(0.72, 0.74, 0.86)
		draw_texture(icon, at - half, tint)
		var name: String = p["name"]
		var size := _size(font, name)                     # a long one gets the room it needs
		var wide := maxf(LABEL, font.get_string_size(name, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x + 4)
		_write(font, at + Vector2(0, half.y + 9), name, wide, size, Color("ffd479") if p["here"] else Color.WHITE)
		var mark := at + Vector2(half.x - 3, -half.y + 7)
		var quests: Dictionary = p["quests"]
		for kind in [["turn_in", "?"], ["offer", "!"]]:
			if quests.has(kind[0]):
				_write(font, mark, kind[1], 16, 18, Color("ffd479"))
				mark.x += 9
		if quests.has("target"):
			var c := mark + Vector2(0, -6)
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -6), c + Vector2(5, 0), c + Vector2(0, 6), c + Vector2(-5, 0)]), Color("ff9d4d"))
		if p["shop"]:
			_write(font, at + Vector2(-half.x, -half.y + 7), "$", 16, 15, Color("9be08a"))
	if halon and here != Vector2.ZERO:
		draw_texture_rect(halon, Rect2(here + Vector2(-36, -20), Vector2(30, 30)), false)    # beside his place


## Centred text with a dark edge, readable over trees and water.
func _write(font: Font, at: Vector2, text: String, width: float, size: int, color: Color) -> void:
	var from := at - Vector2(width / 2, 0)
	draw_string_outline(font, from, text, HORIZONTAL_ALIGNMENT_CENTER, width, size, 4, Color("141020"))
	draw_string(font, from, text, HORIZONTAL_ALIGNMENT_CENTER, width, size, color)


## Long names are written smaller so they don't run into the next place.
func _size(font: Font, name: String) -> int:
	var size := 10
	while size > 7 and font.get_string_size(name, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > LABEL - 2:
		size -= 1
	return size
