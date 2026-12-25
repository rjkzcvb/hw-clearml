"""Точка входа контейнеров.

Ссылки на файлы (датасеты, модели) ClearML хранит как http://localhost:8081/...,
чтобы их можно было открыть из браузера на Mac. Внутри контейнера localhost - это
сам контейнер, поэтому пробрасываем localhost:8008/8081 на нужные сервисы compose.
"""
import asyncio
import os
import subprocess
import sys

FORWARD = {8008: "apiserver", 8081: "fileserver"}


async def pipe(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


def handler(host, port):
    async def handle(reader, writer):
        try:
            up_reader, up_writer = await asyncio.open_connection(host, port)
        except OSError:
            writer.close()
            return
        await asyncio.gather(pipe(reader, up_writer), pipe(up_reader, writer))
    return handle


async def forward():
    for port, host in FORWARD.items():
        await asyncio.start_server(handler(host, port), "127.0.0.1", port)
    await asyncio.Event().wait()


if sys.argv[1:] == ["--forward"]:
    asyncio.run(forward())
else:
    import time
    subprocess.Popen([sys.executable, __file__, "--forward"])
    time.sleep(1)
    os.execvp(sys.argv[1], sys.argv[1:])
