"""Uji alur penuh lewat API Flask tanpa kamera: pindai 6 sisi lalu selesaikan.

    python tests/test_alur.py
"""
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bridge  # noqa: E402
from app import app  # noqa: E402
import cube_solver_final as solver  # noqa: E402

BGR = {"white": (235, 235, 235), "yellow": (0, 220, 240), "blue": (180, 80, 10),
       "red": (20, 20, 200), "green": (60, 170, 20), "orange": (0, 110, 250)}


def jpeg(face=None):
    img = np.full((360, 640, 3), 40, np.uint8)
    if face is not None:
        cv2.rectangle(img, (212, 72), (428, 288), (12, 12, 12), -1)
        for r in range(3):
            for c in range(3):
                x, y = 218 + c * 70, 78 + r * 70
                cv2.rectangle(img, (x, y), (x + 63, y + 63), BGR[str(face[r][c])], -1)
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()


def solved_cube():
    cube = solver.Cube()
    for color in cube.state:
        cube.state[color] = np.full((3, 3), color, "<U6")
    return cube


def main():
    cube = solved_cube()
    for turn in "R U R' U' F L2".split():
        cube.call_turn(turn)

    client = app.test_client()
    sid = client.post("/api/start").get_json()["sid"]
    session = bridge.get_session(sid)
    frames = 0

    def send(face=None, n=1):
        nonlocal frames
        for _ in range(n):
            res = client.post(f"/api/frame/{sid}", data=jpeg(face))
            assert res.status_code == 200
            assert "X-Error" not in res.headers, res.headers["X-Error"]
            frames += 1

    start = time.time()
    for color in solver.COLORS:
        send(n=2)
        send(cube.state[color], 3)
        client.post(f"/api/key/{sid}", json={"key": "y"})
        send(cube.state[color], 2)
        # setelah dikonfirmasi, program menunggu kubus diputar ke sisi berikutnya
        nxt = {"white": "yellow", "yellow": "blue", "blue": "red",
               "red": "green", "green": "orange", "orange": "green"}[color]
        send(n=2)
        send(cube.state[nxt], 3)
    # begitu pindaian beres, make_turn() langsung menerapkan putaran pertama ke
    # model kubusnya, jadi pembandingnya juga harus diputar sekali
    first = solver.reform_solution(cube.get_solution())[0]
    expected = solved_cube()
    expected.copy(cube)
    expected.call_turn(first)
    for color in solver.COLORS:
        assert np.array_equal(session.mod.cube.state[color], expected.state[color]), color
    print(f"Pindai 6 sisi OK ({frames} frame, {time.time() - start:.1f} detik)")

    solution = solver.reform_solution(cube.get_solution())
    center = "none"
    for turn in solution:
        valid = {"U": ["green", "red"], "D": ["green", "red"],
                 "R": ["green"], "L": ["green"]}.get(turn[0], ["red"])
        center = center if center in valid else valid[0]
        send(n=2)
        send(cube.state[center], 3)
        cube.call_turn(turn)
        send(n=2)
        send(cube.state[center], 3)
    for color in cube.state:
        assert len(set(cube.state[color].flatten())) == 1, "kubus belum selesai"
    print(f"Solusi {len(solution)} putaran, kubus selesai")
    client.post(f"/api/key/{sid}", json={"key": "q"})
    send(cube.state[center], 1)
    session.thread.join(timeout=5)
    assert not session.thread.is_alive() and session.error is None, session.error
    print("Sesi ditutup tanpa error")


if __name__ == "__main__":
    main()
