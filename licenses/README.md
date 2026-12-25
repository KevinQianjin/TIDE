# Credits and licenses

TIDE is maintained by [CHEN Qianjin](https://github.com/KevinQianjin). The [project license](../LICENSE) covers the original TIDE contributions. Bundled components retain their own licenses.

| Component | Source and terms |
| --- | --- |
| BLACK BOX world model and board benchmark | Derived from [RioluMeltan/MTTWorldModel at d9659af](https://github.com/RioluMeltan/MTTWorldModel/tree/d9659afaee15d0e849060ef838ef3cd125c4903d). [MIT, BLACK BOX contributors](../app/LICENSE). See [Three.js for the board](../app/bbx/ui/THREE-SOURCE.md) and its [license](../app/bbx/ui/THREE-LICENSE.txt). |
| Glass controls | [bilalgursen/liquid-glass at 38ed8b9](https://github.com/bilalgursen/liquid-glass/tree/38ed8b9b2792e80cc6878230f395318a9c1d4d61) by Bilal Abdullah Gürşen. [MIT](Liquid-Glass.txt). |
| City frontend | [Packages and notices](Frontend-notices.txt), including Three.js, React and fonts. [Locked versions](../frontend/package-lock.json). |
| Windows runtime | [CPython 3.14.6 embeddable package](https://www.python.org/ftp/python/3.14.6/python-3.14.6-embed-amd64.zip) for AMD64 and its [license](Python.txt). Each [wheel](../runtime/wheels/) contains its own package metadata and licensing information. |

## City artwork

The [surface maps](../frontend/public/static/surface/) include [Poly Haven CC0 assets](https://polyhaven.com/license) from the `asphalt_01`, `asphalt_02`, `concrete_pavers`, `concrete_wall_004`, `aerial_rocks_02`, `bark_brown_01` and `leafy_grass` sets.

The foliage and façade atlases (`banyan`, `fanpalm`, `trees`, `housing`, `office`, `shops` and `windows`) use generated imagery. The README animations are edited captures of the running 3D application. Their playback speed is independent of simulation time.
