# Switchback

Pick a real road anywhere on the map. Get a 3D one you can drive down, render, or take into Blender and games.

![Tail of the Dragon, rendered in Blender](screenshots/tail-of-the-dragon.png)

Bends, slopes and banks come from real map and elevation data. In towns you get the real buildings, crossings and street trees.

![7th Avenue, New York, rendered in Blender](screenshots/new-york.png)

## Use it

Download [`docs/index.html`](docs/index.html) and open it in your browser. There is nothing to install. It needs an internet connection for the map data.

1. Click a road, or search for a place.
2. Choose how much of it you want, up to 25 km (12 km in towns).
3. Press **Build this road** and drive through it.
4. Press **Export**.

## What you can export

| Format | Notes |
|---|---|
| Blender file (.blend) | Opens straight away in Blender 5.3 or newer, with lighting, fog and a drive-along camera |
| BeamNG.drive map | A zip for your mods folder. Not tested in the game yet |
| 3D model (.glb) | For Blender, Unity, Unreal or Godot |
| Blender import zip | For Blender 4.2 or newer, using `app/src/switchback_blender.py` as an add-on |

## Good to know

- Some detail is made up: shop fronts, street lamp positions, and wall materials where the map has none.
- Where few trees are mapped, they are placed from satellite colour and parks.
- Bridges other than the road you picked are left out. There are no cars or people.
- Long roads make big files. 25 km is roughly 220 MB as a .blend.

## Build it yourself

```
npm install
npm run build
```

That writes `docs/index.html`. The code is in `app/src`:

- `core.js`: road shape, ground, guardrails, forest
- `city.js`: buildings, streets, crossings, street trees
- `viewer.js`: the 3D view
- `blend.js`: writes .blend files in the browser, from templates made by `tools/make_templates.py`
- `export.js`: GLB, BeamNG and the Blender zip

## License

The code is under the [Apache License 2.0](LICENSE): it is free to use, change and share, including commercially. If you share Switchback or something based on it, keep the license and the [NOTICE](NOTICE) file, which credits Dj vrYT, and say which files you changed.

Made something with Switchback? A link back is appreciated.

Models, textures and map data have their own licenses, listed in [CREDITS.md](CREDITS.md). Keep those credits if you share what you make.
