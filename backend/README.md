# Narada Chatbot Backend

## Setup

### 1. Install Python with pyenv

#### 1.1 Install pyenv

For macOS:

```bash
brew install pyenv
```

For Ubuntu:

```bash
curl https://pyenv.run | bash
```

Add pyenv to your shell configuration file (`~/.bashrc` or `~/.zshrc`):

```bash
# pyenv configuration
export PATH="$HOME/.pyenv/bin:$PATH"
eval "$(pyenv init --path)"
eval "$(pyenv virtualenv-init -)"
```

Reload the shell:

```bash
source ~/.bashrc  # or source ~/.zshrc
```

#### 1.2 Install a Specific Python Version

List available Python versions:

```bash
pyenv install --list
```

Install your desired version (e.g., 3.11.2):

```bash
pyenv install 3.11.2
```

Set the Python version for the project:

```bash
pyenv local 3.11.2
```

Verify the Python version:

```bash
python --version
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate the Virtual Environment

#### For macOS/Linux:

```bash
source .venv/bin/activate
```

#### For Windows:

```bash
.venv\Scripts\activate
```

### 4. Install Dependencies

Update pip to the latest version:

```bash
pip install --upgrade pip
```

Install required packages:

```bash
pip install -r requirements.txt
```

### 5. Configuration

Create a `.env` file in the root of the project by copying the `.env.template` file:

```bash
cp .env.template .env
```

Update the `.env` file with your Azure credentials for OpenAI and Blob Storage.

### 6. Run the FastAPI Application

```bash
uvicorn main:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

## Testing the API

You can access the automatically generated API documentation at:
http://127.0.0.1:8000/docs
