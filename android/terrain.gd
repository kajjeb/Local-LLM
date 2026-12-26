extends RefCounted
## The lie of the land for one place: forest, clearings and winding trails. It comes from
## the place's id and exits only, so it never changes when a creature dies, an item is
## picked up or someone leaves. build() gives:
##   rows   "T" forest (solid), "o" water, "," trail, "." grass, "f" flowers
##   exits  the server's exits with "cells" (the gap in the edge) and "inward"
##   spots  where creatures can stand (the middles of the outer clearings)
##   stands where people stand (round the middle clearing)

const W := 52
const H := 32
const CENTER := Vector2i(26, 17)
# where the exits can be, per side: the first tile of a two-tile gap
const GAPS := {
	"left": [Vector2i(0, 16), Vector2i(0, 7)], "right": [Vector2i(51, 16), Vector2i(51, 7)],
	"top": [Vector2i(31, 0), Vector2i(17, 0)], "bottom": [Vector2i(21, 31), Vector2i(36, 31)]}
# the outer clearings, going round: north-west, north, north-east, south-east, south, south-west
const ROUND := [Vector2i(10, 9), Vector2i(25, 6), Vector2i(41, 8), Vector2i(42, 23), Vector2i(28, 27), Vector2i(10, 24)]
const STANDS := [Vector2i(-4, -2), Vector2i(4, -2), Vector2i(-4, 3), Vector2i(4, 3), Vector2i(-6, 0),
	Vector2i(6, 1), Vector2i(-1, -4), Vector2i(2, 4)]


static func build(id: String, exits: Array, safe: bool) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(id)
	var edge := FastNoiseLite.new()                 # ragged edges for the clearings
	edge.seed = hash(id)
	edge.frequency = 0.17
	var rows := []
	for y in H:
		var row := []
		row.resize(W)
		row.fill("T")
		rows.append(row)

	var rooms := []
	for c in ROUND:
		var at: Vector2i = c + Vector2i(rng.randi_range(-3, 3), rng.randi_range(-2, 2))
		rooms.append(at)
		_clearing(rows, edge, at, Vector2(rng.randf_range(4.0, 6.5), rng.randf_range(3.2, 4.5)))
	var middle := CENTER + Vector2i(rng.randi_range(-2, 2), rng.randi_range(-1, 1))
	_clearing(rows, edge, middle, Vector2(rng.randf_range(8.0, 9.5), rng.randf_range(5.5, 6.5)))

	# trails: round the outer clearings, with one stretch left out, and two or three into the middle
	var closed := rng.randi_range(0, 5)
	for i in 6:
		if i != closed:
			_trail(rows, rng, rooms[i], rooms[(i + 1) % 6], 1.5, false)
	for i in [closed, (closed + 1) % 6, (closed + 3 + rng.randi_range(0, 1)) % 6]:
		_trail(rows, rng, middle, rooms[i], 1.7, i != closed)

	var taken := {}
	var out := []
	for e in exits:
		for side in _side(int(e["dx"]), int(e["dy"])):
			var free: Array = GAPS[side].filter(func(g): return not taken.has(g))
			if free.is_empty():
				continue
			var g: Vector2i = free[0]
			taken[g] = true
			var along := Vector2i(0, 1) if side in ["left", "right"] else Vector2i(1, 0)
			var inward: Vector2i = {"left": Vector2i(1, 0), "right": Vector2i(-1, 0),
				"top": Vector2i(0, 1), "bottom": Vector2i(0, -1)}[side]
			var mouth := g + inward * 3
			var near := middle                      # the trail comes from the closest clearing
			for room in rooms:
				if Vector2(room - mouth).length() < Vector2(near - mouth).length():
					near = room
			_trail(rows, rng, near, mouth, 1.7, true)
			_trail(rows, rng, middle, near, 1.6, true)
			for k in 4:
				for c in [g + inward * k, g + along + inward * k]:
					rows[c.y][c.x] = ","
			out.append({"id": e["id"], "name": e["name"], "cells": [g, g + along], "inward": inward, "side": side})
			break

	if safe:                                        # a pool in one of the outer clearings
		var pool: Vector2i = rooms[0] + Vector2i(0, -1)
		for y in range(pool.y - 2, pool.y + 3):
			for x in range(pool.x - 3, pool.x + 4):
				if Vector2(x - pool.x, (y - pool.y) * 1.7).length() < 3.0 and rows[y][x] != ",":
					rows[y][x] = "o"
	for y in range(1, H - 1):
		for x in range(1, W - 1):
			if rows[y][x] == "." and rng.randf() > 0.965:
				rows[y][x] = "f"

	var spots := rooms.duplicate()
	for room in rooms:
		spots.append(room + Vector2i(2, 1))
	spots = spots.filter(func(p): return rows[p.y][p.x] != "o")     # not in the pool
	var stands := []
	for s in STANDS:
		var at: Vector2i = middle + s
		stands.append(at)
		for dy in [-1, 0, 1]:                       # room around each person
			for dx in [-1, 0, 1]:
				if rows[at.y + dy][at.x + dx] == "T":
					rows[at.y + dy][at.x + dx] = "."
	return {"rows": rows.map(func(row): return "".join(PackedStringArray(row))),
		"exits": out, "spots": spots, "clearings": rooms, "stands": stands, "middle": middle}


static func _open(rows: Array, x: int, y: int, kind: String) -> void:
	if x > 0 and y > 0 and x < W - 1 and y < H - 1:
		if kind == "," or rows[y][x] == "T":
			rows[y][x] = kind


static func _clearing(rows: Array, edge: FastNoiseLite, at: Vector2i, size: Vector2) -> void:
	for y in range(at.y - 9, at.y + 10):
		for x in range(at.x - 13, at.x + 14):
			var d := Vector2((x - at.x) / size.x, (y - at.y) / size.y).length()
			if d + edge.get_noise_2d(x * 2.0, y * 2.0) * 0.45 < 1.0:
				_open(rows, x, y, ".")


## A trail that wanders from a to b: grass `wide` tiles each side, and worn earth down the middle.
static func _trail(rows: Array, rng: RandomNumberGenerator, a: Vector2i, b: Vector2i, wide: float, worn: bool) -> void:
	var from := Vector2(a)
	var to := Vector2(b)
	var across := (to - from).orthogonal().normalized()
	var bend1 := from.lerp(to, 0.33) + across * rng.randf_range(-5.0, 5.0)
	var bend2 := from.lerp(to, 0.67) + across * rng.randf_range(-5.0, 5.0)
	var steps := int(from.distance_to(to) * 3.0) + 2
	for i in steps + 1:
		var p := from.bezier_interpolate(bend1, bend2, to, float(i) / steps)
		p = p.clamp(Vector2(2, 2), Vector2(W - 4, H - 4))
		for y in range(int(p.y) - 3, int(p.y) + 5):
			for x in range(int(p.x) - 3, int(p.x) + 5):
				var d := Vector2(x, y).distance_to(p + Vector2(0.5, 0.5))
				if worn and d < 1.15:
					_open(rows, x, y, ",")
				elif d < wide + 0.4:
					_open(rows, x, y, ".")


static func _side(dx: int, dy: int) -> Array:
	var order := []
	if absi(dx) >= absi(dy):
		order = ["right" if dx > 0 else "left", "bottom" if dy > 0 else "top"]
	else:
		order = ["bottom" if dy > 0 else "top", "right" if dx > 0 else "left"]
	for s in ["right", "left", "top", "bottom"]:
		if not s in order:
			order.append(s)
	return order
