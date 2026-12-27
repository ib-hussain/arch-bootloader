# Maintainer: Ibrahim Hussain <ibrahimbeaconarion@gmail.com>
# Arch Rice Bootloader, based on pearOS Ploader and upstream rEFInd.

pkgname=arch-rice-bootloader
pkgver=1
pkgrel=2
pkgdesc="Arch Rice Pack's graphical UEFI boot manager (rEFInd/Ploader fork)"
arch=('x86_64')
url='https://github.com/ib-hussain/arch-bootloader'
license=('GPL3')
depends=('bash' 'dosfstools' 'efibootmgr' 'sbsigntools' 'openssl')
makedepends=('binutils' 'gcc' 'gnu-efi' 'git' 'make')
optdepends=('gptfdisk: detect a non-vfat EFI System Partition'
            'sudo: elevate privileges when running ploader-install as a user')
provides=('ploader')
conflicts=('pearos-bootloader')
options=('!strip')

# archRicePack exports ARCH_RICE_BOOTLOADER_COMMIT so that installations are
# reproducible. Standalone builds use the matching release tag.
_source_repo="${ARCH_RICE_BOOTLOADER_SOURCE:-$url.git}"
if [[ -n "${ARCH_RICE_BOOTLOADER_COMMIT:-}" ]]; then
    source=("arch-bootloader::git+$_source_repo#commit=$ARCH_RICE_BOOTLOADER_COMMIT")
else
    source=("arch-bootloader::git+$_source_repo#tag=v$pkgver-$pkgrel")
fi
sha256sums=('SKIP')

build() {
    cd "$srcdir/arch-bootloader"
    make
}

check() {
    cd "$srcdir/arch-bootloader/release/$pkgver"
    sha256sum -c SHA256SUMS
    sbverify --cert ib-hussain.pem ploader_x64.efi
    openssl x509 -in ib-hussain.pem -outform DER | cmp - ib-hussain.cer
}

package() {
    cd "$srcdir/arch-bootloader"

    # Preserve the exact signed release bytes. Also provide the build from
    # source for owners who sign with their own persistent firmware key.
    install -Dm644 ploader/ploader_x64.efi "$pkgdir/usr/share/$pkgname/unsigned/ploader_x64.efi"
    install -Dm644 "release/$pkgver"/ib-hussain.{cer,pem} -t "$pkgdir/usr/share/$pkgname/"
    install -Dm644 "release/$pkgver/ploader_x64.efi" \
        "$pkgdir/usr/share/$pkgname/ploader_x64.efi"
    install -Dm644 gptsync/gptsync_x64.efi \
        "$pkgdir/usr/share/$pkgname/tools_x64/gptsync_x64.efi"

    install -Dm644 ploader.conf-sample \
        "$pkgdir/usr/share/$pkgname/ploader.conf-sample"
    install -Dm644 ploader-sbat.csv \
        "$pkgdir/usr/share/$pkgname/ploader-sbat.csv"
    install -Dm644 ploader-sbat-local.csv \
        "$pkgdir/usr/share/$pkgname/ploader-sbat-local.csv"
    git rev-parse HEAD >"$pkgdir/.arch-rice-bootloader-source-commit"
    install -Dm644 "$pkgdir/.arch-rice-bootloader-source-commit" \
        "$pkgdir/usr/share/$pkgname/SOURCE_COMMIT"
    rm -f "$pkgdir/.arch-rice-bootloader-source-commit"

    cp -a theme "$pkgdir/usr/share/$pkgname/theme"
    install -Dm644 bootsound.wav "$pkgdir/usr/share/$pkgname/bootsound.wav"
    install -Dm644 efifs-drivers/*.efi \
        -t "$pkgdir/usr/share/$pkgname/drivers_x64/"

    install -Dm755 ploader-install "$pkgdir/usr/bin/ploader-install"
    install -Dm755 ploader-mkrlconf "$pkgdir/usr/bin/ploader-mkrlconf"
    install -Dm755 ploader-sync-kernel "$pkgdir/usr/bin/ploader-sync-kernel"

    install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
    install -Dm644 README.txt "$pkgdir/usr/share/doc/$pkgname/README.upstream.txt"
    install -Dm644 BUILDING.txt "$pkgdir/usr/share/doc/$pkgname/BUILDING.txt"
    install -Dm644 CREDITS.txt "$pkgdir/usr/share/doc/$pkgname/CREDITS.txt"
    install -Dm644 LICENSE.txt "$pkgdir/usr/share/licenses/$pkgname/LICENSE.txt"
    install -Dm644 COPYING.txt "$pkgdir/usr/share/licenses/$pkgname/COPYING.txt"
    install -Dm644 theme/LICENSE.Inter.txt \
        "$pkgdir/usr/share/licenses/$pkgname/Inter-OFL.txt"
}
