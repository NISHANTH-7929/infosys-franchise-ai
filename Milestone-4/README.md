# FranchiseOps AI — Milestone 4 (Docker Deployment)

FranchiseOps AI is a franchise-operations application packaged as a Docker service. This milestone replaces notebook-based startup with a repeatable container workflow using Docker Compose, NVIDIA GPU access, persistent SQLite storage, and a persistent Hugging Face model cache.

> **Platform:** Windows 10/11 + Docker Desktop (WSL 2 backend)  
> **Default service:** `app`  
> **Container port:** `8000`

**Docker changes in this version** (application code unchanged from the team's Milestone 4 by Dhanush R):

| Change | Why |
|---|---|
| Base image `python:3.10-slim` instead of `nvidia/cuda:12.4.1-cudnn-runtime` | The PyTorch CUDA wheel already bundles CUDA 12.4 and cuDNN; the CUDA base image added a second copy plus compilers. Same pinned packages, smaller image. |
| Entrypoint line endings fixed during the build | A Windows checkout with CRLF line endings would otherwise stop the container with `bash: not found`. |
| `docker-compose.cpu.yml` | Runs the app on machines without an NVIDIA GPU. |
| `wslconfig.example` and the *C: drive fills up* troubleshooting entry | Tested on a 16 GB RAM laptop: Docker's disk image and the Windows page file filled C: until the disk image was moved and memory was capped. |

---

## 1. What this deployment contains

- **FastAPI application:** serves the web interface and application APIs.
- **Background worker:** runs the application's operational simulation and agent-cycle work.
- **GPU-enabled AI layer:** uses NVIDIA CUDA and PyTorch for compatible model workloads.
- **Language model:** Qwen 2.5 Instruct, selected according to detected GPU VRAM unless `LLM_MODEL` is explicitly set.
- **Translation model:** Facebook NLLB-200 distilled 600M by default.
- **Retrieval models:** multilingual sentence embeddings and a cross-encoder reranker.
- **Persistent database:** SQLite database stored under `/data` in a named Docker volume.
- **Persistent model cache:** Hugging Face downloads stored under `/models/huggingface` in a named Docker volume.
- **Admin safeguards:** server-side protection prevents the final remaining Admin from demoting or deleting that account.
- **Users & access:** searchable, table-based account management for creating users, changing roles, locking/unlocking accounts, assigning outlets, and deleting accounts.

The application UI may become available before all AI models have finished downloading and loading. Model status is available from **Admin → GPU & models**.

---

## 2. Prerequisites

Install and configure the following before starting the project:

1. **Git for Windows** — to clone this repository.
2. **Docker Desktop** — use the WSL 2 backend and keep Docker Desktop running while using the application.
3. **WSL 2** — enabled in Windows.
4. **NVIDIA GPU driver** — a current Windows driver that supports GPU compute through WSL 2 / Docker Desktop.
5. **NVIDIA GPU** — required for the application's CUDA-based LLM loading path. The Dockerfile installs PyTorch 2.5.1 for CUDA 12.4. No NVIDIA GPU? Use the CPU-only mode in section 5: everything except the LLM-written Copilot text still works.
6. **Disk space and internet access** — the GPU image is about 10 GB and the first launch downloads about 4 GB of AI models, all stored inside Docker Desktop's disk image. Keep about 25 GB free on the drive that holds it (see section 10, *C: drive fills up*, to put it on another drive).

The project was configured and used with an NVIDIA GeForce RTX 4050 Laptop GPU (6 GB VRAM). For a GPU with less than 8 GB VRAM, the application's default LLM selection tries Qwen 2.5 1.5B Instruct first and then the 0.5B model if required. Actual memory use depends on the other models and workloads running at the same time.

### Check the local tools

Open **Windows PowerShell** and run:

```powershell
wsl --status
docker version
docker compose version
nvidia-smi
```

`docker version` should show both Client and Server sections. `nvidia-smi` should show the NVIDIA GPU in Windows.

---

## 3. Clone the repository

Open PowerShell and clone the repository:

```powershell
cd "$env:USERPROFILE\Desktop"
git clone https://github.com/NISHANTH-7929/infosys-franchise-ai.git
```

Move into the Milestone-4 project directory:

```powershell
cd ".\infosys-franchise-ai\Milestone-4"
```

Confirm that the Docker files are present:

```powershell
Get-ChildItem -Force
```

The current directory should contain at least:

```text
Milestone-4/
├── app/
├── Dockerfile
├── docker-compose.yml
├── docker-compose.cpu.yml
├── docker-entrypoint.sh
├── requirements.txt
├── wslconfig.example
├── .dockerignore
├── .gitignore
├── .env.example
└── README.md
```

**Important:** run all `docker compose` commands from this `Milestone-4` directory. Compose reads `docker-compose.yml` and `.env` from the current project directory.

---

## 4. Create and configure the environment file

Create your local `.env` file from the example:

```powershell
Copy-Item .env.example .env
notepad .env
```

Review the settings. At minimum, change the administrator password before using the application with non-demo data or exposing it beyond your own computer.

| Variable | Purpose | Default |
|---|---|---|
| `APP_PORT` | Host port used to open the application | `8000` |
| `DATA_VOLUME_NAME` | Optional explicit name of an existing database volume to reuse | blank (uses the Compose default volume name) |
| `DEMO_MODE` | Creates the standard demo accounts when enabled | `1` |
| `ADMIN_EMAIL_ID` | Email address for the `admin` username | `admin@infosys.com` |
| `ADMIN_PASSWORD` | Password synchronized to the `admin` account when admin sync is enabled | `Admin@123` |
| `SYNC_ADMIN_ACCOUNT` | Synchronizes the configured Admin account when the container starts | `1` |
| `HF_TOKEN` | Optional Hugging Face access token | blank |
| `LLM_MODEL` | Optional override for the automatically selected Qwen model | blank |
| `NLLB_MODEL` | Translation model identifier | `facebook/nllb-200-distilled-600M` |
| `JWT_SECRET_KEY` | Optional fixed JWT signing key; blank uses a persisted generated secret | blank |

Save and close Notepad after editing `.env`.

### Administrator synchronization behavior

With `SYNC_ADMIN_ACCOUNT=1`, the Docker entrypoint runs the admin synchronization script at each container start. It ensures the username `admin` has the configured `ADMIN_EMAIL_ID`, `ADMIN_PASSWORD`, and `Admin` role, and clears that account's failed-login and lock fields.

This is useful for recovering the configured Admin account. However, it also means that changing the administrator password from inside the UI will be overwritten by the `.env` password at the next container start while synchronization remains enabled.

After the initial administrator account is set up and recovered, set:

```env
SYNC_ADMIN_ACCOUNT=0
```

Then recreate the app container so it receives the changed environment variable:

```powershell
docker compose up -d --force-recreate app
```

Keep the `.env` file private. It is excluded by the repository's `.gitignore` and `.dockerignore` rules; do not commit it.

### Demo accounts

With `DEMO_MODE=1`, the application initializes these demo accounts if they do not already exist:

| Username | Email | Initial password | Role |
|---|---|---|---|
| `admin` | Value of `ADMIN_EMAIL_ID` | Value of `ADMIN_PASSWORD` | Admin |
| `owner` | `owner@infosys.com` | `Demo@1234` | Franchise Owner |
| `manager` | `manager@infosys.com` | `Demo@1234` | Store Manager |
| `staff` | `staff@infosys.com` | `Demo@1234` | Staff |
| `customer` | `customer@infosys.com` | `Demo@1234` | Customer |

These are demonstration credentials. Change or disable demo access before using real user information. Set `DEMO_MODE=0` to stop creating the non-admin demo accounts on a fresh database.

---

## 5. Build and start the Docker application

First, validate the Compose configuration:

```powershell
docker compose config --quiet
```

Build the image and start the application in the background:

```powershell
docker compose up --build -d
```

<img width="1436" height="791" alt="image" src="https://github.com/user-attachments/assets/aaf8992a-95e4-4eb0-a029-8695d86b15f3" />


Check the service status:

```powershell
docker compose ps
```

Follow the application logs:

```powershell
docker compose logs -f app
```

Press **Ctrl + C** to stop following the logs. This does **not** stop the container.

**CPU-only mode** (no NVIDIA GPU): add the CPU override file to every `docker compose` command. It builds PyTorch for CPU (a much smaller image) and removes the GPU reservation:

```powershell
docker compose -f docker-compose.yml -f docker-compose.cpu.yml up --build -d
```

The web app, agents, SQL Copilot, RAG search and NLLB translation run on CPU; the Qwen chat model needs CUDA, so it reports an error in **Admin → GPU & models** and the Copilot answers without LLM-written text.

Open the application in a browser:

<http://localhost:8000>

If you changed `APP_PORT` in `.env`, use that port instead. For example, `APP_PORT=8080` means <http://localhost:8080>.

### First-start behavior

The first build installs Python 3.10, PyTorch 2.5.1 (its CUDA 12.4 wheel brings the CUDA and cuDNN libraries with it, so no separate CUDA base image is needed) and the pinned application requirements. On first launch, the application initializes its SQLite data and starts model downloads and loading in background threads.

The application can respond in the browser before all AI models are ready. Open **Admin → GPU & models** to monitor the LLM, NLLB translation model, embedding model, and reranker. Keep the container running and maintain internet connectivity until the initial downloads finish. Later starts reuse the model cache stored in the Docker volume.

---

## 6. Verify the application and GPU

<img width="1577" height="798" alt="image" src="https://github.com/user-attachments/assets/c10e3b3b-5797-420e-9da2-689e39d7a8dc" />

## Copilot Insights:

<img width="1591" height="956" alt="image" src="https://github.com/user-attachments/assets/2a88683d-f0ee-4eac-8503-3d6c56d93c6d" />


<img width="1527" height="815" alt="image" src="https://github.com/user-attachments/assets/aafc51e7-3803-4726-a19a-1ea795f3e23f" />

<img width="1413" height="568" alt="image" src="https://github.com/user-attachments/assets/c2a6119a-0b35-47bd-bd8d-c7a195d24937" />

<img width="1296" height="757" alt="image" src="https://github.com/user-attachments/assets/ce37a12f-466c-46b0-9661-001e9bc1b50a" />



### Check the application health endpoint

Run in PowerShell:

```powershell
Invoke-RestMethod http://localhost:8000/api/health | ConvertTo-Json -Depth 8
```

The endpoint returns application health and the GPU/model status reported by the app.

### Check CUDA from inside the container

```powershell
docker compose exec app python -c "import torch; print('CUDA available:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'No GPU detected')"
```

Then check NVIDIA visibility inside the container:

```powershell
docker compose exec app nvidia-smi
```

For a CUDA-enabled deployment, `torch.cuda.is_available()` should return `True`, and `nvidia-smi` should show the GPU. The model panel should eventually report the model states as `ready` (or show a specific error if a model could not load).

---

## 7. Persistent storage and database safety

Docker Compose defines two named volumes:

| Volume | Container path | Contents |
|---|---|---|
| `franchiseops_data` | `/data` | SQLite database and persisted runtime secrets |
| `franchiseops_hf_cache` | `/models/huggingface` | Downloaded Hugging Face models and cache files |

The database volume has the explicit default Docker volume name `franchiseops_ai_docker_franchiseops_data`. The Hugging Face cache volume is managed by Compose under the current project name.

Rebuilding the image, restarting the app, or running `docker compose down` does not remove named volumes.

### Reuse an existing database volume (optional)

If you already have a previous FranchiseOps AI Docker deployment and need to continue using its database, do not start with a new empty volume. First list the containers:

```powershell
docker ps -a
```

Inspect the previous application container's `/data` mount (replace the name if your old container has a different name):

```powershell
docker inspect franchiseops-ai-notebook --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}'
```

Copy the exact volume name returned by that command into `.env`:

```env
DATA_VOLUME_NAME=the_exact_existing_volume_name
```

Then start the new deployment. Verify the account and data in the application before removing or changing the old deployment. If `DATA_VOLUME_NAME` is left blank, Compose uses its configured default database volume and creates a new database if that volume does not already exist.

### Back up the database

Create a consistent SQLite backup inside the persistent data directory:

```powershell
docker compose exec -T app python -c "import sqlite3,config; s=sqlite3.connect(config.DB_PATH); d=sqlite3.connect('/data/franchise_database.backup.db'); s.backup(d); d.close(); s.close(); print('Database backup created at /data/franchise_database.backup.db')"
```

Copy the backup to the current Windows directory:

```powershell
$container = (docker compose ps -q app).Trim()
docker cp "${container}:/data/franchise_database.backup.db" ".\franchise_database.backup.db"
```

Keep backup files secure. They may contain account and application data. Do not commit them to GitHub.

> **Do not run `docker compose down -v` unless you intentionally want to delete the database and model-cache volumes.**

---

## 8. Admin access protection and account management

The backend enforces a minimum of one account with the `Admin` role:

- The final remaining Admin cannot demote their own account or another final Admin account.
- The final remaining Admin cannot be deleted through the account-management or data-subject erasure paths.
- The protection is enforced server-side, not only by disabling a button in the interface.
- To demote or delete an Admin, promote another account to `Admin` first.
- Locked Admin accounts are still counted when checking whether another Admin remains.

In **Admin → Users & access**, an Admin can create accounts, search by username or email, change roles, lock/unlock accounts, assign outlet scope, and delete accounts from the account table. Available actions depend on role and account state.

---

## 9. Useful Docker commands

Run these commands from the `Milestone-4` directory.

| Task | PowerShell command |
|---|---|
| Start existing container | `docker compose up -d` |
| Build and start | `docker compose up --build -d` |
| View running services | `docker compose ps` |
| Follow app logs | `docker compose logs -f app` |
| Show last 100 log lines | `docker compose logs --tail 100 app` |
| Restart app | `docker compose restart app` |
| Rebuild after source changes | `docker compose up -d --build` |
| Recreate app after `.env` changes | `docker compose up -d --force-recreate app` |
| Open a shell in the app container | `docker compose exec app bash` |
| Stop app and remove its Compose network | `docker compose down` |

To stop the project without deleting stored data:

```powershell
docker compose down
```

To start it again later:

```powershell
docker compose up -d
```

Do not use `docker compose down -v` for a normal stop.

---

## 10. Troubleshooting

### `docker` is not recognized or the Docker daemon is unavailable

- Start Docker Desktop from the Windows Start menu.
- Wait until Docker Desktop reports that the engine is running.
- Confirm the WSL 2 backend is enabled.
- Run `docker version` again and verify that the Server section is present.

### `no configuration file provided` or Compose cannot find the project

Make sure PowerShell is in the directory containing `docker-compose.yml`:

```powershell
Get-Location
Get-ChildItem docker-compose.yml
```

If the file is not found, navigate to `infosys-franchise-ai\Milestone-4`.

### Port 8000 is already in use

Change `APP_PORT` in `.env` to an unused Windows port, for example:

```env
APP_PORT=8080
```

Recreate the app container:

```powershell
docker compose up -d --force-recreate app
```

Open <http://localhost:8080>.

### CUDA is `False` or the container cannot see the GPU

- Update the NVIDIA Windows driver.
- Confirm `nvidia-smi` works in Windows.
- Confirm Docker Desktop is running with the WSL 2 backend.
- Check that the installed Docker Desktop / Compose version supports NVIDIA GPU access.
- Inspect logs with `docker compose logs --tail 200 app`.

The app can still serve its web interface even when GPU initialization fails, but its configured LLM loading path requires CUDA. Check **Admin → GPU & models** for the reported error.

### The page opens, but models show `downloading`, `loading`, or `pending`

This is expected during first-time setup. Model files are downloaded in the background. Keep Docker running, check internet connectivity, and monitor:

```powershell
docker compose logs -f app
```

Then refresh **Admin → GPU & models**. Later launches should reuse the Hugging Face cache volume.

### The container exits during startup

Inspect the logs:

```powershell
docker compose logs --tail 200 app
```

Correct the reported configuration or dependency issue, then rebuild:

```powershell
docker compose up -d --build
```

### The C: drive fills up during the build or while the models load

Two different things use C: space on Windows:

1. **Docker Desktop's disk image** (`docker_data.vhdx`): it holds the image (about 10 GB), the database and the model cache (about 4 GB). It lives on C: by default. Move it to a drive with free space: Docker Desktop → **Settings → Resources → Advanced → Disk image location**, choose a folder such as `D:\DockerData`, then **Apply & restart**. Existing images and volumes move with it.
2. **The Windows page file** (`C:\pagefile.sys`): while the AI models load, Docker's WSL 2 VM can use most of the PC's RAM, and Windows then grows the page file on C:. Cap the VM's memory with a `.wslconfig` file:

```powershell
Copy-Item .\wslconfig.example "$env:USERPROFILE\.wslconfig"
notepad "$env:USERPROFILE\.wslconfig"
wsl --shutdown
```

Adjust `memory` (8 GB suits a 16 GB laptop) and `swapFile` (a folder on a drive with free space), save, then start Docker Desktop again. A Windows restart usually shrinks a page file that has already grown.

If a build fails with `failed to extract layer ... error reading from server: EOF`, the disk ran out of space: free space or move the disk image as above, then run the build again (finished layers are cached).

### Admin login credentials are not the values expected

Check `ADMIN_EMAIL_ID`, `ADMIN_PASSWORD`, and `SYNC_ADMIN_ACCOUNT` in `.env`. When `SYNC_ADMIN_ACCOUNT=1`, the configured values are reapplied on each container start. After editing `.env`, recreate the app container:

```powershell
docker compose up -d --force-recreate app
```

---

## 11. Repository hygiene

Do not commit any of the following:

- `.env` or access tokens / passwords.
- SQLite database files (`*.db`, `*.sqlite`, `*.sqlite3`) or backups.
- Downloaded model weights or Hugging Face cache directories.
- Python virtual environments, bytecode, or temporary logs.

The repository includes `.gitignore` and `.dockerignore` rules for common local secrets, databases, caches and generated files. Review `git status` before committing changes.

---

## 12. Project structure

```text
Milestone-4/
├── app/
│   ├── server.py
│   ├── worker.py
│   ├── config.py
│   ├── gpu.py
│   ├── authx.py
│   ├── live_engine.py
│   ├── rag.py
│   ├── privacy.py
│   ├── static/
│   │   ├── index.html
│   │   ├── app.js
│   │   ├── style.css
│   │   └── vendor/
│   └── ... application modules ...
├── Dockerfile
├── docker-compose.yml
├── docker-compose.cpu.yml    # CPU-only override
├── docker-entrypoint.sh
├── requirements.txt
├── wslconfig.example         # optional Windows memory cap for Docker
├── .env.example
├── .dockerignore
├── .gitignore
└── README.md
```

---

## 13. Deployment summary

After cloning the repository and configuring `.env`, the essential commands are:

```powershell
cd "$env:USERPROFILE\Desktop\infosys-franchise-ai\Milestone-4"
Copy-Item .env.example .env
notepad .env
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs -f app
```

Then open <http://localhost:8000> and verify the application and model status under **Admin → GPU & models**.
