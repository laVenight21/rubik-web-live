# Rubik Web Solver

**Coba aplikasi:** https://lavenight21.pythonanywhere.com/

Project akhir KSM Computer Vision, FIK UPN "Veteran" Jakarta (2026/2027).

| Anggota |
|---|
| Muhammad Azzam Al Hannan |
| Khaeilafhi Fhahleffie |
| Muhammad Dzakwan Nurrizqi |

A web-based Rubik's Cube solver that uses a webcam to scan the six faces of a 3×3 Rubik's Cube, recognize sticker colors, and generate a solving sequence.

## Features

- Webcam-based scanning of Rubik's Cube faces
- Sticker color recognition using OpenCV
- Cube-state validation and solving
- Step-by-step solving sequence

## Technologies

- Python
- Flask
- OpenCV
- NumPy
- Kociemba
- HTML, CSS, and JavaScript

## Project Structure

```text
rubik-web-live/
├── app.py
├── bridge.py
├── cube_solver_final.py
├── requirements.txt
├── Procfile
├── .gitignore
├── config/
├── docs/
├── evaluation/
├── tests/
├── static/
│   ├── app.js
│   └── style.css
└── templates/
    └── index.html
```

## Run Locally

1. Clone this repository:

   ```bash
   git clone https://github.com/laVenight21/rubik-web-live.git
   cd rubik-web-live
   ```

2. Create and activate a virtual environment (optional but recommended):

   ```bash
   python -m venv venv
   ```

   Windows:

   ```bash
   venv\Scripts\activate
   ```

   macOS/Linux:

   ```bash
   source venv/bin/activate
   ```

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Start the application:

   ```bash
   python app.py
   ```

5. Open the local address shown in the terminal (commonly `http://127.0.0.1:5000`).

## Computer Vision Method

This project uses traditional computer vision techniques with OpenCV to locate sticker regions and classify sticker colors. Color recognition is based on image processing (such as HSV color ranges), rather than a trained deep-learning model.

The recognized colors are arranged into a cube state, which is then passed to the Kociemba solver to calculate a solution.

## Dataset and Evaluation

No neural network is trained, so there are no `.pt`, `.h5` or `.onnx` files. The detection parameters are listed in [`config/parameter.json`](config/parameter.json).

Evaluation uses synthetic images (330 test images, 11 conditions, fixed seed):

| Metric | Result |
|---|---|
| 3x3 grid found | 99.1% |
| Sticker accuracy | 80.6% |
| Full face correct (9/9) | 59.7% |
| Macro precision / recall / F1 | 99.2% / 80.6% / 0.888 |

Low light, glare and tinted light are the main failure cases. Synthetic results do not represent real-camera performance.

![Accuracy per condition](docs/akurasi_per_kondisi.png)

```bash
pip install -r requirements.txt
python evaluation/evaluate.py                    # synthetic data
python evaluation/evaluate.py --real data/real   # your own labelled photos
python tests/test_alur.py                        # end-to-end test through the API
```

For real photos, name each file with 9 color letters (W Y B R G O), row by row, e.g. `WRGBWOYYR_01.jpg`.

## Third-Party Libraries

OpenCV, NumPy, Flask, Gunicorn and [kociemba](https://pypi.org/project/kociemba/) (two-phase algorithm by Herbert Kociemba).

## Notes

- Recognition quality can be affected by lighting, camera focus, reflections, and webcam quality.
- Make sure the cube is scanned according to the application's on-screen instructions.
- This project is intended for academic and learning purposes.

## License

No license has been specified yet. Contact the repository owner before reusing or distributing this project.
