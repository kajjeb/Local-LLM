"""
rpg_shop.py: coins and shops for the slime RPG. No model needed.

Money is copper coins (book ch 55: 1 copper is about $1; 100 copper = 1 silver). The book's slime
has no use for coins himself, but Lohan sells loot for them, so the game does the same: creatures
and players drop things with a "value", a place with a "shop" buys them and sells its list.

  place: "shop": {"name": ..., "sells": {item_id: price}}     (it buys any item that has a "value")
  item:  "value": copper coins when you sell it
Save: state["player"]["coins"] (missing in old saves = 0).
"""


def money(n):
    return f"{n} copper" if n < 100 else f"{n // 100} silver" + (f" {n % 100} copper" if n % 100 else "") + f" ({n} copper)"


def shop_here(state):
    p = state["player"]
    return state["world"]["locations"][p["location"]].get("shop")


def look(state):
    """What the sheet and the buttons need: the shop's name, what it sells and what it would buy from your bag."""
    shop, items, p = shop_here(state), state["world"]["items"], state["player"]
    if not shop:
        return None
    return {"name": shop["name"],
            "sells": [{"id": i, "name": items[i]["name"], "price": c} for i, c in shop["sells"].items()],
            "buys": [{"id": i, "name": items[i]["name"], "price": items[i]["value"], "count": n}
                     for i, n in p["inventory"].items() if "value" in items[i]]}


def t_shop(state, action="list", item="", count="1", *, find_item, refresh_load, log, carry_ok):
    """list / buy / sell. Python checks the money, the stock list and the load; the model only tells it."""
    p, items = state["player"], state["world"]["items"]
    shop = shop_here(state)
    if not shop:
        return {"error": "there is no shop here (the Great Horizon Bazaar in Thalendor has one)"}
    action = (action or "list").lower().strip()
    if action in ("list", ""):
        return {"shop": look(state), "your_coins": money(p.get("coins", 0))}
    if action not in ("buy", "sell"):
        return {"error": "action must be list, buy or sell"}
    try:
        n = None if str(count).lower().strip() == "all" else max(1, int(count or 1))
    except ValueError:
        return {"error": "count must be a number or 'all'"}
    if action == "buy":
        i = find_item(list(shop["sells"]), item, items)
        if not i:
            return {"error": f"the shop doesn't sell '{item}'", "sells": {items[x]["name"]: c for x, c in shop["sells"].items()}}
        n = n or 1
        cost = shop["sells"][i] * n
        if p.get("coins", 0) < cost:
            return {"error": f"{n} x {items[i]['name']} costs {money(cost)}, you have {money(p.get('coins', 0))}"}
        if not carry_ok(items[i]["weight"] * n):
            return {"error": f"too heavy: you can't carry {n} x {items[i]['name']} on top of what you hold"}
        p["coins"] = p.get("coins", 0) - cost
        p["inventory"][i] = p["inventory"].get(i, 0) + n
        refresh_load(state)
        log(state, f"bought {n} x {items[i]['name']} for {cost} copper")
        return {"bought": items[i]["name"], "count": n, "paid": money(cost), "coins_left": money(p["coins"])}
    sellable = [i for i in p["inventory"] if "value" in items[i]]
    i = find_item(sellable, item, items)
    if not i:
        return {"error": f"you have no '{item}' to sell", "you_could_sell": {items[x]["name"]: items[x]["value"] for x in sellable}}
    n = p["inventory"][i] if n is None else min(n, p["inventory"][i])
    gain = items[i]["value"] * n
    p["inventory"][i] -= n
    if p["inventory"][i] <= 0:
        del p["inventory"][i]
    p["coins"] = p.get("coins", 0) + gain
    refresh_load(state)
    log(state, f"sold {n} x {items[i]['name']} for {gain} copper")
    return {"sold": items[i]["name"], "count": n, "received": money(gain), "coins": money(p["coins"])}
