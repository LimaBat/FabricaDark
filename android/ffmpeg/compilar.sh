#!/usr/bin/env bash
# Fábrica Dark 3.4 (item 12) — compila o FFmpeg e o FFprobe para Android (com x264, LAME e libass), como programas
# que o app roda direto. Eles vão dentro do app com os nomes libffmpeg.so e libffprobe.so (o Android só deixa rodar
# programas que estejam na pasta das bibliotecas do app). Uso: compilar.sh <arm64-v8a|x86_64> <pasta de saída>
set -euo pipefail
ABI="$1"
SAIDA="$(realpath -m "$2")"
API=24
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_LATEST_HOME:-}}"
[ -d "$NDK" ] || { echo "NDK não encontrado"; exit 1; }
TC="$NDK/toolchains/llvm/prebuilt/linux-x86_64"
case "$ABI" in
  arm64-v8a) HOST=aarch64-linux-android; ARCH=aarch64; CPU=armv8-a; MESON_CPU=aarch64; MESON_FAM=aarch64 ;;
  x86_64)    HOST=x86_64-linux-android;  ARCH=x86_64;  CPU=x86-64;  MESON_CPU=x86_64;  MESON_FAM=x86_64 ;;
  *) echo "ABI desconhecida: $ABI"; exit 1 ;;
esac
OBRA="$PWD/obra/$ABI"
PREFIX="$OBRA/prefixo"
FONTES="$PWD/obra/fontes"
mkdir -p "$PREFIX/lib/pkgconfig" "$PREFIX/include" "$FONTES" "$SAIDA"
export CC="$TC/bin/${HOST}${API}-clang"
export CXX="$TC/bin/${HOST}${API}-clang++"
export AR="$TC/bin/llvm-ar" RANLIB="$TC/bin/llvm-ranlib" STRIP="$TC/bin/llvm-strip" NM="$TC/bin/llvm-nm"
export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig" PKG_CONFIG_LIBDIR="$PREFIX/lib/pkgconfig"
export CFLAGS="-O2 -fPIC -I$PREFIX/include" CXXFLAGS="-O2 -fPIC -I$PREFIX/include" LDFLAGS="-L$PREFIX/lib"
J=$(nproc)

baixar() {   # baixar <url> <arquivo>
  [ -s "$FONTES/$2" ] || curl -fL --retry 4 --retry-delay 5 -o "$FONTES/$2" "$1"
}
abrir() {    # abrir <arquivo> <pasta> — descompacta uma cópia limpa para esta ABI
  rm -rf "$OBRA/$2"; mkdir -p "$OBRA/$2"
  tar -xf "$FONTES/$1" -C "$OBRA/$2" --strip-components=1
  cd "$OBRA/$2"
}

cat > "$OBRA/cruzado.txt" <<CRUZ
[binaries]
c = '$CC'
cpp = '$CXX'
ar = '$AR'
strip = '$STRIP'
pkg-config = 'pkg-config'
[host_machine]
system = 'android'
cpu_family = '$MESON_FAM'
cpu = '$MESON_CPU'
endian = 'little'
[built-in options]
c_args = ['-fPIC']
cpp_args = ['-fPIC']
CRUZ

# a HarfBuzz é C++: o FFmpeg leva a libc++ estática; um "-lstdc++" que venha do pkg-config cai num arquivo vazio
"$AR" rcs "$PREFIX/lib/libstdc++.a"

echo "== x264"
baixar https://code.videolan.org/videolan/x264/-/archive/stable/x264-stable.tar.bz2 x264.tar.bz2
abrir x264.tar.bz2 x264
ASM_X264=""; [ "$ABI" = "x86_64" ] && ASM_X264="--disable-asm"
./configure --prefix="$PREFIX" --host="$HOST" --cross-prefix="$TC/bin/llvm-" --sysroot="$TC/sysroot" \
  --enable-static --enable-pic --disable-cli --disable-opencl $ASM_X264
make -j"$J" && make install

echo "== LAME (mp3)"
baixar https://downloads.sourceforge.net/project/lame/lame/3.100/lame-3.100.tar.gz lame.tar.gz
abrir lame.tar.gz lame
./configure --prefix="$PREFIX" --host="$HOST" --enable-static --disable-shared --disable-frontend \
  --disable-gtktest --with-pic
make -j"$J" && make install

echo "== FreeType"
baixar https://download.savannah.gnu.org/releases/freetype/freetype-2.13.3.tar.xz freetype.tar.xz || \
  baixar https://sourceforge.net/projects/freetype/files/freetype2/2.13.3/freetype-2.13.3.tar.xz/download freetype.tar.xz
abrir freetype.tar.xz freetype
./configure --prefix="$PREFIX" --host="$HOST" --enable-static --disable-shared --with-pic \
  --with-zlib=yes --with-png=no --with-harfbuzz=no --with-bzip2=no --with-brotli=no
make -j"$J" && make install

echo "== FriBidi"
baixar https://github.com/fribidi/fribidi/releases/download/v1.0.16/fribidi-1.0.16.tar.xz fribidi.tar.xz
abrir fribidi.tar.xz fribidi
meson setup sai --cross-file "$OBRA/cruzado.txt" --prefix="$PREFIX" --libdir=lib --default-library=static \
  --buildtype=release -Ddocs=false -Dbin=false -Dtests=false
ninja -C sai install

echo "== HarfBuzz"
baixar https://github.com/harfbuzz/harfbuzz/releases/download/10.4.0/harfbuzz-10.4.0.tar.xz harfbuzz.tar.xz
abrir harfbuzz.tar.xz harfbuzz
meson setup sai --cross-file "$OBRA/cruzado.txt" --prefix="$PREFIX" --libdir=lib --default-library=static \
  --buildtype=release -Dfreetype=enabled -Dglib=disabled -Dgobject=disabled -Dcairo=disabled -Dicu=disabled \
  -Dchafa=disabled -Dtests=disabled -Ddocs=disabled -Dintrospection=disabled -Dutilities=disabled
ninja -C sai install

echo "== libass"
baixar https://github.com/libass/libass/releases/download/0.17.3/libass-0.17.3.tar.xz libass.tar.xz
abrir libass.tar.xz libass
ASM_ASS=""; [ "$ABI" = "x86_64" ] && ASM_ASS="--disable-asm"
./configure --prefix="$PREFIX" --host="$HOST" --enable-static --disable-shared --with-pic \
  --disable-fontconfig --disable-require-system-font-provider $ASM_ASS
make -j"$J" && make install

echo "== FFmpeg"
baixar https://ffmpeg.org/releases/ffmpeg-7.1.1.tar.xz ffmpeg.tar.xz
abrir ffmpeg.tar.xz ffmpeg
ASM_FF=""; [ "$ABI" = "x86_64" ] && ASM_FF="--disable-x86asm"
./configure --prefix="$PREFIX" --target-os=android --arch="$ARCH" --cpu="$CPU" --enable-cross-compile \
  --cc="$CC" --cxx="$CXX" --ar="$AR" --ranlib="$RANLIB" --strip="$STRIP" --nm="$NM" --sysroot="$TC/sysroot" \
  --pkg-config=pkg-config --pkg-config-flags=--static \
  --enable-gpl --enable-version3 --enable-libx264 --enable-libmp3lame --enable-libass --enable-libfreetype \
  --enable-libfribidi --enable-libharfbuzz --enable-zlib \
  --disable-doc --disable-ffplay --enable-ffmpeg --enable-ffprobe --disable-shared --enable-static \
  --disable-debug --enable-pic --disable-vulkan --disable-jni --disable-mediacodec --disable-indevs \
  --disable-outdevs --disable-network $ASM_FF \
  --extra-cflags="-I$PREFIX/include" \
  --extra-ldflags="-L$PREFIX/lib -Wl,-z,max-page-size=16384" \
  --extra-libs="-lc++_static -lc++abi -lm"
make -j"$J"
"$STRIP" ffmpeg ffprobe
cp ffmpeg "$SAIDA/libffmpeg.so"
cp ffprobe "$SAIDA/libffprobe.so"
ls -la "$SAIDA"
file "$SAIDA"/* || true
echo "== pronto: $ABI"
