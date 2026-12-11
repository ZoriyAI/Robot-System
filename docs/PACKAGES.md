# GitHub Packages distribution

The OCI image is a distribution artifact, **not a running operating system or a containerized training environment**. It contains the exact Studio ZIP, Robot X bootable ISO, public CPU measurements, validation receipt and checksums from a published release. The source and noncommercial license remain at the [repository](../README.md).

The release package workflow verifies both GitHub asset SHA-256 digests and the release's SHA256SUMS before publishing. It extracts the built and subsequently pulled image and checks all packaged bytes again. Package tags match release tags; no unverified latest tag is used.

After the package has been published and its visibility is public, extract the release without executing the container:

~~~bash
docker pull ghcr.io/zoriyai/robot-system:v0.2.0-beta.4
id=$(docker create --entrypoint /not-executed ghcr.io/zoriyai/robot-system:v0.2.0-beta.4)
mkdir -p robot-system-release
docker cp "$id:/release/." robot-system-release/
docker rm "$id"
cd robot-system-release
sha256sum -c SHA256SUMS
~~~

Use the [Studio instructions](STUDIO.en.md) or [Robot X ISO guide](ISO.en.md) to run the extracted files on a supported Linux/QEMU host. The original [release](https://github.com/ZoriyAI/Robot-System/releases/tag/v0.2.0-beta.4) is also available without a registry client. Package visibility is set separately on GitHub if necessary; never assume an anonymous pull works until tested.
