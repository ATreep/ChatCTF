docker build -t kali-cmd:1.0 ./image
docker save kali-cmd:1.0 | zstd -T0 -19 > kali-cmd-image.tar.zst