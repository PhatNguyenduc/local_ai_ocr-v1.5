# 📚 Local AI OCR - API Documentation

> REST API for local OCR using Ollama + Vision Language Models  
> **Compatible with Study Agent** - Drop-in replacement for Landing-AI OCR

[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://www.docker.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green.svg)](https://fastapi.tiangolo.com/)

## 🎯 Features

- 🖼️ **OCR Images**: Support PNG, JPG, TIFF, BMP, WebP
- 📄 **OCR PDF**: Process all pages or specific range
- 📸 **Extract Images as JPG**: Extract embedded images from PDF for slide generator
- 🔄 **Landing-AI Compatible**: Drop-in replacement for Study Agent
- 🏷️ **Structured Extraction**: Auto-extract title, concepts, bullet points
- 🌐 **Docker Ready**: Easy deployment with docker-compose

---

## 🚀 Quick Start

### 1. Khởi động dịch vụ

```bash
# Clone và chạy
cd local_ai_ocr-v1.5
docker-compose up -d

# Xem logs
docker-compose logs -f
```

### 2. Đợi model được tải (lần đầu)

Lần đầu tiên chạy, model `minicpm-v:8b` (~5GB) sẽ được tải xuống tự động.

```bash
docker logs -f local-ocr-model-loader
```

### 3. Test API

```bash
# Health check
curl http://localhost:8001/health

# OCR image
curl -X POST http://localhost:8001/ocr \
  -F "file=@image.png" \
  -F "prompt=markdown"

# Parse document (Study Agent compatible)
curl -X POST http://localhost:8001/parse \
  -F "file=@document.pdf" \
  -F "extract_images=true"

# Extract images as JPG
curl -X POST http://localhost:8001/extract-images \
  -F "file=@document.pdf" \
  -F "include_pages=true"
```

---

## 📡 API Endpoints

### Basic Endpoints

| Endpoint      | Method | Description      |
| ------------- | ------ | ---------------- |
| `/`           | GET    | API info         |
| `/health`     | GET    | Health check     |
| `/models`     | GET    | List models      |
| `/ocr`        | POST   | OCR single image |
| `/ocr/pdf`    | POST   | OCR PDF file     |
| `/ocr/base64` | POST   | OCR from base64  |

### Study Agent Compatible Endpoints ⭐

| Endpoint                      | Method | Description                          |
| ----------------------------- | ------ | ------------------------------------ |
| `/parse`                      | POST   | Parse document → markdown + chunks   |
| `/extract-images`             | POST   | Extract images as JPG                |
| `/process-document`           | POST   | Full processing with structured data |
| `/images/{doc_id}/{filename}` | GET    | Get extracted image                  |

---

### POST /parse ⭐

Parse document (Landing-AI ADE compatible). Returns markdown, chunks, and extracted images.

```bash
curl -X POST http://localhost:8001/parse \
  -F "file=@document.pdf" \
  -F "extract_images=true"
```

**Response:**

```json
{
  "status": "success",
  "doc_id": "doc_abc123_1699999999",
  "markdown": "## Page 1\n\nContent here...",
  "chunks": [
    {
      "chunk_id": "chunk_1",
      "type": "text",
      "content": "Content of page 1...",
      "page": 0,
      "grounding": { "page": 1 }
    }
  ],
  "images": [
    {
      "image_id": "img_1",
      "context": "Image extracted from page 1",
      "page": 0,
      "type": "figure",
      "keywords": ["architecture", "diagram"],
      "url": "http://localhost:8001/images/doc_abc123/doc_abc123_img_1_p1.jpg",
      "width": 800,
      "height": 600
    }
  ],
  "total_pages": 5,
  "processing_time": 12.5
}
```

---

### POST /extract-images ⭐

Extract all images from PDF as JPG files. Perfect for Slide Generator.

```bash
curl -X POST http://localhost:8001/extract-images \
  -F "file=@document.pdf" \
  -F "include_pages=true" \
  -F "dpi=150"
```

**Parameters:**

- `include_pages`: Also render each page as JPG (default: false)
- `dpi`: DPI for page rendering (default: 150)

**Response:**

```json
{
  "status": "success",
  "doc_id": "doc_abc123_1699999999",
  "images": [
    {
      "image_id": "img_1",
      "url": "http://localhost:8001/images/doc_abc123/doc_abc123_img_1_p1.jpg",
      "page": 0,
      "type": "figure",
      "width": 800,
      "height": 600
    },
    {
      "image_id": "page_1",
      "url": "http://localhost:8001/images/doc_abc123/doc_abc123_page_1.jpg",
      "page": 0,
      "type": "page"
    }
  ],
  "total_images": 2,
  "processing_time": 1.2
}
```

---

### POST /process-document ⭐

Full document processing with structured content extraction.

```bash
curl -X POST http://localhost:8001/process-document \
  -F "file=@document.pdf" \
  -F "extract_images=true" \
  -F "extract_structured=true"
```

**Response:**

```json
{
  "status": "success",
  "doc_id": "doc_abc123_1699999999",
  "markdown": "Full document content...",
  "structured_content": {
    "title": "Document Title",
    "key_concepts": ["concept1", "concept2"],
    "points": ["Point 1", "Point 2", "Point 3"],
    "tables": []
  },
  "chunks": [...],
  "images": [...],
  "total_pages": 5,
  "processing_time": 15.2
}
```

---

### Basic OCR Endpoints

#### POST /ocr

OCR a single image.

```bash
curl -X POST http://localhost:8001/ocr \
  -F "file=@image.png" \
  -F "prompt=markdown"
```

**Prompts:** `ocr`, `free`, `markdown`, `structured`

#### POST /ocr/pdf

OCR PDF file.

```bash
curl -X POST http://localhost:8001/ocr/pdf \
  -F "file=@document.pdf" \
  -F "start_page=1" \
  -F "end_page=5"
```

---

## 🐍 Python Client for Study Agent

### Installation

Copy `api/study_agent_client.py` to your Study Agent project.

### Usage

```python
from study_agent_client import LocalOCRClient, LandingAIADEWrapper

# Option 1: Direct client
client = LocalOCRClient(base_url="http://localhost:8001")

# Parse document (returns markdown + images)
result = client.parse_document("document.pdf")
print(result['markdown'])

for img in result['images']:
    print(f"Image: {img['url']}")
    print(f"Keywords: {img['keywords']}")

# Extract images only (for slide generator)
images = client.extract_images("document.pdf", include_pages=True)
for img in images:
    print(f"{img['image_id']}: {img['url']}")

# Option 2: Landing-AI compatible wrapper
# Drop-in replacement for Landing-AI ADE
wrapper = LandingAIADEWrapper(base_url="http://localhost:8001")
result = wrapper.parse("document.pdf")
```

### Replace Landing-AI in Study Agent

In your Study Agent's `landingai_processor.py`:

```python
# Before (Landing-AI)
# from landingai_ade import LandingAIADE
# client = LandingAIADE()

# After (Local OCR)
from study_agent_client import LandingAIADEWrapper
client = LandingAIADEWrapper(base_url="http://localhost:8001")

# Same interface!
result = client.parse(file_path)
```

---

## 🎨 Image Metadata for Slide Generator

The extracted images include metadata optimized for slide generation:

```json
{
  "image_id": "img_1",
  "context": "Image extracted from page 1",
  "description": "Embedded image 1 from page 1",
  "page": 0,
  "type": "figure",
  "keywords": ["architecture", "diagram", "model"],
  "relevance_score": 0.0,
  "used": false,
  "path": "/app/extracted_images/doc_xxx/image.jpg",
  "url": "http://localhost:8001/images/doc_xxx/image.jpg",
  "width": 800,
  "height": 600
}
```

### Smart Image Matching

Use `keywords` for matching images with slide content:

```python
def match_image_to_slide(slide_keywords, images):
    """Match images to slide based on keyword overlap."""
    best_match = None
    best_score = 0

    for img in images:
        if img['used']:
            continue

        # Calculate keyword overlap
        overlap = len(set(slide_keywords) & set(img['keywords']))
        score = overlap / max(len(slide_keywords), 1)

        if score > best_score:
            best_score = score
            best_match = img

    if best_match:
        best_match['used'] = True

    return best_match
```

---

## 🔧 Configuration

### Environment Variables

| Variable               | Default                 | Description             |
| ---------------------- | ----------------------- | ----------------------- |
| `OLLAMA_HOST`          | `http://ollama:11434`   | Ollama server URL       |
| `OCR_MODEL`            | `minicpm-v:8b`          | Vision model            |
| `MAX_FILE_SIZE`        | `52428800` (50MB)       | Max upload size         |
| `EXTRACTED_IMAGES_DIR` | `/app/extracted_images` | Image storage           |
| `API_BASE_URL`         | `http://localhost:8001` | Base URL for image URLs |

### GPU Support

Uncomment in `docker-compose.yml`:

```yaml
ollama:
  deploy:
    resources:
      reservations:
        devices:
          - driver: nvidia
            count: 1
            capabilities: [gpu]
```

### Alternative Models

Edit `docker-compose.yml`:

```yaml
ocr-api:
  environment:
    - OCR_MODEL=llava:7b # or llava:13b
```

Models for OCR:

- `minicpm-v:8b` - Fast, lightweight (recommended)
- `llava:7b` - Balanced
- `llava:13b` - More accurate but slower

---

## 📁 Project Structure

```
local_ai_ocr-v1.5/
├── api/
│   ├── api_server.py        # FastAPI server (main)
│   ├── study_agent_client.py # Python client for Study Agent
│   ├── ocr_client.py         # Basic OCR client
│   └── requirements.txt
├── docker-compose.yml
├── Dockerfile
└── README_API.md
```

---

## 🛑 Stop Service

```bash
docker-compose down

# Remove volumes (will need to re-download model)
docker-compose down -v
```

---

## 🔧 Troubleshooting

### Ollama Connection Failed

```bash
# Check Ollama is running
curl http://localhost:11434/api/tags

# Restart
docker-compose restart ollama
```

### Model Not Loaded

```bash
docker exec -it local-ocr-ollama ollama pull minicpm-v:8b
```

### Images Not Found

```bash
docker exec -it local-ocr-api ls -la /app/extracted_images/
```

---

## 📝 Notes

- First run downloads model (~5GB), takes 5-10 minutes
- With NVIDIA GPU, OCR is 5-10x faster
- Memory: ~8GB RAM (or ~6GB VRAM with GPU)

---

## 📄 License

MIT License

---

Made with ❤️ for Study Agent Integration
