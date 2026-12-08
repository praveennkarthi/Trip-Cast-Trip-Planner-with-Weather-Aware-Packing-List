"""Rule engine: forecast -> packing list. Pure Python (no Django)."""

BASE_ITEMS = [
    ('ID proof', 'Essentials'),
    ('Wallet and some cash', 'Essentials'),
    ('Phone charger', 'Electronics'),
    ('Power bank', 'Electronics'),
    ('Medicines and first-aid', 'Essentials'),
    ('Toothbrush and toiletries', 'Toiletries'),
    ('T-shirts', 'Clothing'),
    ('Pants / shorts', 'Clothing'),
    ('Underwear and socks', 'Clothing'),
    ('Comfortable shoes', 'Clothing'),
]

# (rule name, test function over the forecast summary, items to add)
RULES = [
    ('heavy rain', lambda s: s['max_rain'] >= 50,
     [('Umbrella', 'Rain gear'), ('Raincoat', 'Rain gear'), ('Waterproof bag cover', 'Rain gear')]),
    ('light rain', lambda s: 30 <= s['max_rain'] < 50,
     [('Compact umbrella', 'Rain gear')]),
    ('cold', lambda s: s['min_temp'] <= 15,
     [('Jacket', 'Cold weather'), ('Thermal wear', 'Cold weather'), ('Woollen socks', 'Cold weather')]),
    ('very cold', lambda s: s['min_temp'] <= 5,
     [('Gloves', 'Cold weather'), ('Woollen cap', 'Cold weather')]),
    ('hot', lambda s: s['max_temp'] >= 32,
     [('Sunscreen', 'Sun protection'), ('Cap or hat', 'Sun protection'),
      ('Sunglasses', 'Sun protection'), ('Water bottle', 'Essentials')]),
    ('big temperature swing', lambda s: s['max_temp'] - s['min_temp'] >= 12,
     [('Layered clothing', 'Clothing')]),
]


def summarize(days):
    """days: list of dicts with temp_max, temp_min, rain_percent."""
    return {
        'max_temp': max(d['temp_max'] for d in days),
        'min_temp': min(d['temp_min'] for d in days),
        'max_rain': max(d['rain_percent'] for d in days),
    }


def generate_items(days):
    """Return an ordered, de-duplicated list of (name, category)."""
    wanted = list(BASE_ITEMS)
    if days:
        summary = summarize(days)
        for _name, test, items in RULES:
            if test(summary):
                wanted.extend(items)
    seen, result = set(), []
    for name, category in wanted:
        key = name.lower()
        if key not in seen:
            seen.add(key)
            result.append((name, category))
    return result
