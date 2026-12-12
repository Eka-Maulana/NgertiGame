#!/usr/bin/env bash
# Membangun alat kompres untuk Android (dijalankan di GitHub Actions, butuh Android NDK).
#   bash bangun_alat.sh <abi> <folder_keluaran>
#   abi: arm64-v8a | armeabi-v7a
# Hasil (siap dimasukkan ke app/src/main/jniLibs/<abi>/):
#   libffmpeg.so                  (ffmpeg statis: vorbis, mp3/lame, opus, vp8/vpx, theora, x264, aac)
#                                 ffprobe tidak dibangun: info media dibaca dari 'ffmpeg -i' (hemat beberapa MB)
#   libpngkecil.so                (pengganti pngquant + optipng, lihat pngkecil.c)
# Variabel: ANDROID_NDK_HOME (atau ANDROID_NDK_LATEST_HOME), API (bawaan 24), KERJA (folder kerja).
set -euo pipefail

ABI="${1:?abi}"
KELUAR="$(mkdir -p "${2:?folder keluaran}" && cd "$2" && pwd)"
API="${API:-24}"
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_LATEST_HOME:-}}"
[ "$ABI" = host ] || [ -d "$NDK" ] || { echo "ANDROID_NDK_HOME belum diatur"; exit 1; }
SINI="$(cd "$(dirname "$0")" && pwd)"
KERJA="${KERJA:-$PWD/_bangun_$ABI}"
SRC="$KERJA/src"; PREFIX="$KERJA/prefix"
mkdir -p "$SRC" "$PREFIX/lib/pkgconfig" "$PREFIX/include"
JOBS="$(nproc 2>/dev/null || echo 4)"

TC="$NDK/toolchains/llvm/prebuilt/linux-x86_64"
case "$ABI" in
  arm64-v8a)   HOST=aarch64-linux-android;   CLANG=aarch64-linux-android$API-clang
               FF_ARCH=aarch64; FF_CPU=armv8-a; VPX_TGT=arm64-android-gcc; ARCHFLAGS="" ;;
  armeabi-v7a) HOST=arm-linux-androideabi;   CLANG=armv7a-linux-androideabi$API-clang
               FF_ARCH=arm; FF_CPU=armv7-a; VPX_TGT=armv7-android-gcc
               ARCHFLAGS="-march=armv7-a -mfpu=neon -mfloat-abi=softfp -mthumb" ;;
  host)        HOST=x86_64-linux-gnu; FF_ARCH=x86_64; FF_CPU=generic; VPX_TGT=generic-gnu; ARCHFLAGS="" ;;  # uji lokal
  *) echo "ABI tidak dikenal: $ABI"; exit 1 ;;
esac
XPREFIX="$TC/bin/llvm-"
if [ "$ABI" = host ]; then XPREFIX=""
  export CC=clang CXX=clang++ AR=llvm-ar NM=llvm-nm RANLIB=llvm-ranlib STRIP=llvm-strip LD=ld AS=clang
else
  export CC="$TC/bin/$CLANG" CXX="$TC/bin/$CLANG++" AR="$TC/bin/llvm-ar" NM="$TC/bin/llvm-nm"
  export RANLIB="$TC/bin/llvm-ranlib" STRIP="$TC/bin/llvm-strip" LD="$TC/bin/ld.lld" AS="$TC/bin/$CLANG"
fi
export CFLAGS="-O2 -fPIC $ARCHFLAGS -I$PREFIX/include" CXXFLAGS="-O2 -fPIC $ARCHFLAGS"
export LDFLAGS="-L$PREFIX/lib -Wl,-z,max-page-size=16384"
export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig" PKG_CONFIG_LIBDIR="$PREFIX/lib/pkgconfig"
CMAKE_ANDROID=(-DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" -DANDROID_ABI="$ABI"
               -DANDROID_PLATFORM="android-$API")
[ "$ABI" = host ] && CMAKE_ANDROID=()
CMAKE_ANDROID+=(-DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_FIND_ROOT_PATH="$PREFIX" -DCMAKE_INSTALL_PREFIX="$PREFIX"
               -DCMAKE_INSTALL_LIBDIR=lib -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON
               -DBUILD_TESTING=OFF)
CONFIG_SUB="$(ls /usr/share/misc/config.sub /usr/share/automake-*/config.sub 2>/dev/null | head -1 || true)"
CONFIG_GUESS="$(ls /usr/share/misc/config.guess /usr/share/automake-*/config.guess 2>/dev/null | head -1 || true)"

ambil() {  # ambil <folder> <url git> <tag>
  [ -d "$SRC/$1" ] || git clone -q --depth 1 --branch "$3" "$2" "$SRC/$1"
}
perbarui_config() {  # config.sub lama tidak kenal *-linux-android
  [ -n "$CONFIG_SUB" ] || return 0
  find "$1" -name config.sub -exec cp "$CONFIG_SUB" {} \;
  find "$1" -name config.guess -exec cp "$CONFIG_GUESS" {} \;
}
judul() { echo; echo "=================== $* ($ABI) ==================="; }

# ---------- libogg / libvorbis / opus (CMake) ----------
judul ogg
ambil ogg https://github.com/xiph/ogg v1.3.5
cmake -S "$SRC/ogg" -B "$KERJA/b_ogg" "${CMAKE_ANDROID[@]}" -DINSTALL_DOCS=OFF
cmake --build "$KERJA/b_ogg" -j"$JOBS" --target install

judul vorbis
ambil vorbis https://github.com/xiph/vorbis v1.3.7
cmake -S "$SRC/vorbis" -B "$KERJA/b_vorbis" "${CMAKE_ANDROID[@]}" -DOGG_ROOT="$PREFIX" \
      -DOGG_INCLUDE_DIR="$PREFIX/include" -DOGG_LIBRARY="$PREFIX/lib/libogg.a" -DCMAKE_PREFIX_PATH="$PREFIX"
cmake --build "$KERJA/b_vorbis" -j"$JOBS" --target install

judul opus
ambil opus https://github.com/xiph/opus v1.5.2
cmake -S "$SRC/opus" -B "$KERJA/b_opus" "${CMAKE_ANDROID[@]}" -DOPUS_BUILD_PROGRAMS=OFF -DOPUS_BUILD_TESTING=OFF \
      -DOPUS_INSTALL_PKG_CONFIG_MODULE=ON -DOPUS_INSTALL_CMAKE_CONFIG_MODULE=OFF
cmake --build "$KERJA/b_opus" -j"$JOBS" --target install

# ---------- libtheora (autotools) ----------
judul theora
ambil theora https://github.com/xiph/theora v1.2.0
if [ ! -f "$KERJA/theora.ok" ]; then
  ( cd "$SRC/theora"
    [ -x configure ] || ./autogen.sh </dev/null >/dev/null 2>&1 || autoreconf -fi
    perbarui_config .
    ./configure --host="$HOST" --prefix="$PREFIX" --disable-shared --enable-static --with-pic --disable-asm \
      --disable-examples --disable-spec --disable-doc --disable-oggtest --disable-vorbistest --disable-sdltest \
      --with-ogg="$PREFIX" --with-vorbis="$PREFIX"
    make -j"$JOBS" -C lib && make -C lib install && make -C include install && make install-pkgconfigDATA )
  [ -f "$PREFIX/lib/libtheoraenc.a" ] && touch "$KERJA/theora.ok"
fi
[ -f "$PREFIX/lib/pkgconfig/theora.pc" ] || [ -f "$PREFIX/lib/pkgconfig/theoraenc.pc" ]

# ---------- lame (mp3) ----------
judul lame
if [ ! -d "$SRC/lame" ]; then
  curl -fsSL --retry 4 -o "$SRC/lame.tgz" \
    "https://downloads.sourceforge.net/project/lame/lame/3.100/lame-3.100.tar.gz"
  mkdir -p "$SRC/lame" && tar -xzf "$SRC/lame.tgz" -C "$SRC/lame" --strip-components=1
fi
if [ ! -f "$PREFIX/lib/libmp3lame.a" ]; then
  ( cd "$SRC/lame"
    perbarui_config .
    sed -i '/lame_init_old/d' include/libmp3lame.sym || true
    ./configure --host="$HOST" --prefix="$PREFIX" --disable-shared --enable-static --with-pic \
      --disable-frontend --disable-decoder --disable-gtktest
    make -j"$JOBS" && make install )
fi

# ---------- libvpx (vp8) ----------
judul libvpx
ambil libvpx https://github.com/webmproject/libvpx v1.14.1
if [ ! -f "$PREFIX/lib/libvpx.a" ]; then
  bangun_vpx() {
    rm -rf "$KERJA/b_vpx" && mkdir -p "$KERJA/b_vpx" && cd "$KERJA/b_vpx"
    LD="$CC" "$SRC/libvpx/configure" --target="$1" --prefix="$PREFIX" --disable-shared --enable-static --enable-pic \
      --disable-examples --disable-tools --disable-docs --disable-unit-tests --disable-vp9 \
      --enable-vp8 --disable-webm-io --disable-libyuv "${@:2}" \
      && make -j"$JOBS" && make install
  }
  ( bangun_vpx "$VPX_TGT" ) || ( bangun_vpx generic-gnu )   # cadangan: tanpa SIMD
fi

# ---------- x264 ----------
judul x264
ambil x264 https://code.videolan.org/videolan/x264.git stable || ambil x264 https://github.com/mirror/x264 stable
if [ ! -f "$PREFIX/lib/libx264.a" ]; then
  bangun_x264() {
    cd "$SRC/x264" && make distclean >/dev/null 2>&1 || true
    ./configure --host="$HOST" --prefix="$PREFIX" --enable-static --enable-pic --disable-cli --disable-opencl \
      --cross-prefix="$XPREFIX" --extra-cflags="$ARCHFLAGS" "$@" && make -j"$JOBS" && make install
  }
  if [ "$ABI" = armeabi-v7a ]; then ( bangun_x264 --disable-asm ); else ( bangun_x264 ) || ( bangun_x264 --disable-asm ); fi
fi

# ---------- ffmpeg ----------
judul ffmpeg
ambil ffmpeg https://github.com/FFmpeg/FFmpeg n7.1
DEC=aac,aac_latm,mp3,mp3float,mp2,mp2float,vorbis,opus,flac,alac,pcm_s16le,pcm_s16be,pcm_s24le,pcm_s32le,pcm_f32le,pcm_u8
DEC=$DEC,h264,hevc,mpeg4,mpeg1video,mpeg2video,vp8,vp9,theora,vp3,mjpeg,png,gif,webp,flv,h263,wmv1,wmv2,wmv3,vc1,wmav1,wmav2
ENC=aac,libvorbis,libmp3lame,libopus,libvpx_vp8,libtheora,libx264,png,mjpeg
DEMUX=ogg,mov,mp3,matroska,wav,flac,aac,avi,mpegts,mpegps,m4v,h264,hevc,image2,png_pipe,flv,asf
MUX=ogg,ogv,oga,opus,mp4,ipod,mov,mp3,webm,matroska,wav,null
PARSE=aac,aac_latm,h264,hevc,mpeg4video,mpegvideo,vp8,vp9,vp3,vorbis,opus,mpegaudio,flac,mjpeg,png
FILT=buffer,buffersink,abuffer,abuffersink,aresample,aformat,anull,null,format,scale,copy,setpts,asetpts,fps,trim,atrim,setsar,pad,crop
BSF=aac_adtstoasc,h264_mp4toannexb,hevc_mp4toannexb,vp9_superframe,extract_extradata,null
if [ ! -f "$KERJA/b_ffmpeg/ffmpeg" ]; then
  rm -rf "$KERJA/b_ffmpeg" && mkdir -p "$KERJA/b_ffmpeg" && cd "$KERJA/b_ffmpeg"
  ASMOPT=()
  [ "$ABI" = armeabi-v7a ] && ASMOPT=(--enable-neon)
  CROSS=(--target-os=android --enable-cross-compile)
  [ "$ABI" = host ] && CROSS=(--target-os=linux)
  "$SRC/ffmpeg/configure" --prefix="$PREFIX" "${CROSS[@]}" --arch="$FF_ARCH" --cpu="$FF_CPU" \
    --cc="$CC" --cxx="$CXX" --ar="$AR" --nm="$NM" --ranlib="$RANLIB" --strip="$STRIP" \
    --pkg-config=pkg-config --pkg-config-flags=--static \
    --extra-cflags="-O2 -fPIC $ARCHFLAGS -I$PREFIX/include" \
    --extra-ldflags="-L$PREFIX/lib -Wl,-z,max-page-size=16384" --extra-libs="-lm" \
    --enable-gpl --enable-static --disable-shared --disable-doc --disable-debug --disable-network \
    --disable-autodetect --enable-zlib --enable-pthreads \
    --disable-ffplay --enable-ffmpeg --disable-ffprobe --disable-avdevice --disable-postproc \
    --disable-everything --enable-protocol=file,pipe \
    --enable-libvorbis --enable-libmp3lame --enable-libopus --enable-libvpx --enable-libtheora --enable-libx264 \
    --enable-decoder="$DEC" --enable-encoder="$ENC" --enable-demuxer="$DEMUX" --enable-muxer="$MUX" \
    --enable-parser="$PARSE" --enable-filter="$FILT" --enable-bsf="$BSF" "${ASMOPT[@]}" \
    || { tail -60 ffbuild/config.log; exit 1; }
  make -j"$JOBS"
fi

# ---------- pngkecil ----------
judul pngkecil
ambil liq https://github.com/ImageOptim/libimagequant 2.18.0
[ -f "$SRC/lodepng/lodepng.cpp" ] || git clone -q --depth 1 https://github.com/lvandeve/lodepng "$SRC/lodepng"
"$CC" -O2 -fPIE -pie -std=gnu99 -DNDEBUG $ARCHFLAGS -I"$SRC/liq" -I"$SRC/lodepng" -o "$KERJA/pngkecil" \
  "$SINI/pngkecil.c" -x c "$SRC/lodepng/lodepng.cpp" -x none "$SRC"/liq/{libimagequant,blur,kmeans,mediancut,mempool,nearest,pam,remap}.c \
  -lm -Wl,-z,max-page-size=16384

# ---------- salin hasil ----------
cp "$KERJA/b_ffmpeg/ffmpeg" "$KELUAR/libffmpeg.so"
cp "$KERJA/pngkecil" "$KELUAR/libpngkecil.so"
"$STRIP" --strip-unneeded "$KELUAR"/*.so
ls -l "$KELUAR"
echo "Selesai: $ABI"
