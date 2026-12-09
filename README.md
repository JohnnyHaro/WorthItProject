# Welcome to WorthIt - Is this purchase really WorthIt?

WorthIt is a CPSC 362 web app that helps you see how a potential purchase affects your checking balance, monthly budget, and an optional savings goal. It runs locally with sample demo data—you can run checks as a guest or create a local account to save and reload a financial profile.

## Getting started !!

Clone WorthIt with GitHub Desktop or in a terminal.

```sh
git clone https://github.com/JohnnyHaro/WorthItProject.git
cd WorthItProject
```

Use Python 3.12 and Node.js 24. Start each terminal in the project folder that contains `backend` and `frontend`.

## macOS

Check your Python version with `python3.12 --version` and your Node.js version with `node --version`.

### In the first terminal, start FastAPI

```sh
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### In a second terminal, start React through Vite

```sh
cd frontend
npm ci
npm run dev
```

## Windows PowerShell

Check `py -3.12 --version` and `node --version` before starting.

### In the first terminal, start FastAPI

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### In a second terminal, start React through Vite

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

## Open and Test the App

Keep both terminals open. Open [http://127.0.0.1:5173/](http://127.0.0.1:5173/) in your browser, or use the **Local** address Vite prints.

Click **Load demo data** twice from a fresh page for the $180 backpack. Click **Continue** twice, then **Analyze purchase**. The result shows the books contribution dropping from $240 to $170. Click **Play What If** to try the same purchase with a surprise expense.

## Start Ollama (optional)

Only **Explain this trade-off** uses Ollama. Python calculates the verdict and amounts, so the purchase check and What If work without Ollama.

[Install Ollama](https://ollama.com/download) and open it. If it is not already running, start it in its own terminal.

```sh
ollama serve
```

In another terminal, download the model once.

```sh
ollama pull llama3.2
```

With Ollama running, click **Explain this trade-off** on a purchase result. If Ollama is unavailable, the original result stays visible.
