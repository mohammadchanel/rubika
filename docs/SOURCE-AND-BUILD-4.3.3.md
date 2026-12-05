# Rubika-Pro 4.3.3 — Source and Build

This branch contains the readable Latifi patch source and the GitHub Actions build workflow for Rubika-Pro 4.3.3.

## Included files

- source/prepare-rubika-pro-4.3.3.py — readable Python patch that adds the independent 10-second stationary-touch timer.
- source/prepare-rubika-pro-4.3.0.py.gz.b64 — compressed source for the earlier UI/local-color patch stage, decoded by the workflow before use.
- .github/workflows/build-rubika-pro-4.3.3.yml — APK decode, patch, rebuild, signing, verification, artifact upload, and release workflow.
- docs/SOURCE-AND-BUILD-4.3.3.md — this guide.

The upstream application is distributed as an APK, not as an original Gradle project. This repository provides the source-available patch layer and an Apktool-based build recipe; it does not claim that the upstream application's original proprietary source code is included.

## Build on GitHub

1. Open the Actions tab of this repository.
2. Select Build Rubika-Pro 4.3.3.
3. Select Run workflow on branch rubika-pro-4.3.3.
4. When the run completes successfully, download the Rubika-Pro-4.3.3 artifact or open the v4.3.3 release.

A push to branch rubika-pro-4.3.3 that changes the workflow, source, docs, or README also starts the build automatically.

## Build locally

Requirements: Java 17, Python 3.11+, Android SDK Build Tools 35.0.0, curl, gzip, and base64.

~~~bash
mkdir -p tools input work build
curl -fL https://github.com/iBotPeaches/Apktool/releases/download/v3.0.3/apktool_3.0.3.jar -o tools/apktool.jar
curl -fL https://github.com/mohammadchanel/rubika/releases/download/v4.2.7/Rubika-Pro-4.2.7.apk -o input/base.apk
echo '22693fd4ada491f0f113180a29e4ecbc25d153aacfa589cd519cc737e19823ef  input/base.apk' | sha256sum -c -
base64 -d source/prepare-rubika-pro-4.3.0.py.gz.b64 | gzip -dc > tools/prepare-4.3.0.py
java -Xmx5g -jar tools/apktool.jar d -f input/base.apk -o work/apktool
python3 tools/prepare-4.3.0.py work/apktool
python3 source/prepare-rubika-pro-4.3.3.py work/apktool
java -Xmx5g -jar tools/apktool.jar b -f work/apktool -o build/unsigned.apk
~~~

Then use Android SDK zipalign and apksigner to sign build/unsigned.apk. The GitHub workflow includes the complete signing and verification commands.

## Gesture behavior

- A normal tap is handled by the original Rubika click listener.
- The original long-press/preview callbacks remain untouched.
- The separate timer begins on ACTION_DOWN over a DialogCell.
- The local color picker opens after 10,000 ms only if the pointer remains within touch slop.
- ACTION_UP, ACTION_CANCEL, or movement beyond touch slop cancels the pending timer.

## Signing and updates

No GitHub Secrets or user-provided key are required. For each workflow run, CI generates a temporary signing key, signs the APK, and deletes the temporary keystore before uploading the artifacts. This keeps key material out of the repository, but it means signatures differ between builds. Android may require uninstalling an older build before installing a new output signed by a different key. In-place updates across separate CI runs are not guaranteed.

To support in-place updates reliably, all releases must be signed with the same private key. A private signing key must not be published in a public repository.

## Verification limits

The workflow checks APK compilation, APK signature, zip alignment, package name, version metadata, and the expected smali hooks. These checks do not replace installing the APK on a physical Android device and testing taps, preview gestures, and the 10-second hold.
