# campesino-releases

Las versiones publicadas de las apps Campesino: los APK firmados, `catalogo.json` y `feed.xml`. El sitio web y el aviso de versión nueva dentro de cada app leen `catalogo.json`; el código de las apps sigue en sus repos privados.

## Cómo se publica una versión

En el repo de la app, creá el tag de la versión y subilo:

```sh
git tag v1.2.0
git push origin v1.2.0
```

El workflow `publish.yml` de la app llama a `.github/workflows/publish-android.yml` de este repo, que:

1. Compila el APK con la versión del tag (`versionName` 1.2.0, `versionCode` 1002000) y lo firma; sin firma no publica.
2. Comprueba que el APK esté firmado y lleve esa versión.
3. Escribe las notas con los commits desde el tag anterior, agrupadas en Novedades, Mejoras y Correcciones; los commits de CI y de build no aparecen.
4. Publica el APK como release `<app>-v1.2.0` de este repo.
5. Agrega la versión a `releases.json` y regenera `catalogo.json` y `feed.xml`.
6. Si están los secretos de Telegram, lo anuncia en el canal.

El `versionCode` es `mayor × 1.000.000 + menor × 1.000 + parche`, así que siempre crece con la versión. Las builds de cada push a `master` usan el número de corrida, que siempre es menor: un APK de desarrollo no se instala encima de uno publicado.

## Cómo se suma una app

1. Agregá `apps/<id>.json` con la ficha de la app (nombre, frase, plataformas, licencia). `listed: false` la publica en el catálogo pero el sitio no la muestra.
2. En el `build.gradle.kts` de la app, leé la versión y la firma de estas variables:

   ```kotlin
   versionCode = System.getenv("APP_VERSION_CODE")?.toIntOrNull()
       ?: System.getenv("GITHUB_RUN_NUMBER")?.toIntOrNull() ?: 1
   versionName = System.getenv("APP_VERSION_NAME") ?: "1.0"
   // firma: RELEASE_KEYSTORE_PATH, RELEASE_KEYSTORE_PASSWORD, RELEASE_KEY_ALIAS, RELEASE_KEY_PASSWORD
   ```

3. Copiá `.github/workflows/publish.yml` de CampesinoSpeed, cambiá `app:` y apuntá los secretos de firma a los nombres que use ese repo.
4. Agregá al repo de la app el secreto `CAMPESINO_RELEASES_TOKEN`: un token fine-grained con permiso Contents de lectura y escritura solo sobre este repo.

## Archivos

| Archivo | Quién lo escribe | Para qué |
| --- | --- | --- |
| `apps/<id>.json` | A mano | Ficha de cada app |
| `releases.json` | El workflow | Historial de versiones, las últimas 20 por app |
| `catalogo.json` | El workflow | Lo que leen el sitio y las apps |
| `feed.xml` | El workflow | RSS con las últimas 30 versiones |

Si cambiás una ficha, regenerá los archivos con `python scripts/catalog.py build`. Las pruebas corren con `python -m unittest discover -s tests`.
