# 📚 Study Agent - AI-Powered Document to Presentation System

> Hệ thống AI tự động chuyển đổi tài liệu PDF thành slide thuyết trình chất lượng cao với Landing-AI ADE OCR và multi-agent orchestration.

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18+-61DAFB.svg)](https://reactjs.org/)
[![LangChain](https://img.shields.io/badge/LangChain-0.2+-orange.svg)](https://www.langchain.com/)

## 🎯 Tính năng chính

- 🤖 **Multi-Agent System**: Orchestrator điều phối 5 agents chuyên biệt
- 📄 **Landing-AI ADE Integration**: OCR và structured extraction tiên tiến
- 🖼️ **Smart Image Extraction**: Tự động extract và match hình ảnh với slide context
- 📊 **Intelligent Outline Generation**: AI tạo dàn ý từ tài liệu
- 🎨 **Auto Slide Generation**: Tạo PowerPoint với hình ảnh và format đẹp
- 💬 **Interactive Q&A**: Chat với tài liệu thông qua RAG
- 🔄 **Quality Review Loop**: Auto-review và improve outline

## 🏗️ Kiến trúc hệ thống

```
┌─────────────────────────────────────────────────────────────┐
│                      Frontend (React)                       │
│  Document Manager | Chat Interface | Slide Generator        │
└────────────────────────┬────────────────────────────────────┘
                         │ REST API
┌────────────────────────▼────────────────────────────────────┐
│                   Backend (FastAPI)                         │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Core Orchestrator                       │  │
│  │  (Điều phối workflow giữa các agents)              │  │
│  └──────┬──────────┬──────────┬──────────┬────────────┘  │
│         │          │          │          │                 │
│  ┌──────▼───┐ ┌───▼────┐ ┌──▼─────┐ ┌─▼────────┐        │
│  │Document  │ │Summary │ │Reviewer│ │Slide Gen │        │
│  │ Agent    │ │ Agent  │ │ Agent  │ │Agent     │        │
│  └──────┬───┘ └────────┘ └────────┘ └──────────┘        │
│         │                                                  │
│  ┌──────▼──────────────────────────────────────────────┐ │
│  │  Tools Layer                                        │ │
│  │  • Landing-AI Processor (OCR + Extraction)         │ │
│  │  • Simple Image Extractor (Fallback)               │ │
│  │  • PDF Parser                                       │ │
│  │  • Vector Store (ChromaDB)                         │ │
│  └─────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

## 📦 Cấu trúc thư mục

```
study-agent/
├── backend/
│   ├── agents/           # Multi-agent system
│   │   ├── base_agent.py        # Base class cho agents
│   │   ├── document_agent.py    # Document indexing & retrieval
│   │   ├── qa_agent.py          # Q&A với tài liệu
│   │   ├── summarizer_agent.py  # Tạo outline
│   │   ├── reviewer_agent.py    # Review outline
│   │   └── slide_generator.py   # Generate PowerPoint
│   ├── core/
│   │   └── orchestrator.py      # Điều phối workflow
│   ├── tools/
│   │   ├── landingai_processor.py   # Landing-AI ADE integration
│   │   ├── simple_image_extractor.py # Fallback image extraction
│   │   ├── pdf_parser.py            # PDF text extraction
│   │   └── vector_store.py          # ChromaDB wrapper
│   └── main.py           # FastAPI application
│
├── frontend/
│   └── src/
│       ├── components/   # React components
│       ├── features/     # Feature modules
│       │   ├── chat/     # Chat interface
│       │   ├── documents/ # Document management
│       │   └── slides/    # Slide generation
│       └── api/          # API client
│
├── chroma_db/           # Vector database storage
├── extracted_images/    # Extracted images from PDFs
├── processed_documents/ # Processed documents metadata
├── outputs/             # Generated presentations
├── uploads/             # Uploaded PDFs
│
├── .env                 # Environment variables
├── requirements.txt     # Python dependencies
├── docker-compose.yml   # Docker configuration
└── README.md           # This file
```

## 🚀 Cài đặt và chạy

### Prerequisites

- Python 3.9+
- Node.js 18+
- Landing-AI API Key ([Get here](https://landing.ai))
- LLM API Key (OpenAI/Google Gemini/OpenRouter)

### 1. Clone repository

```bash
git clone https://github.com/PhatNguyenduc/study-agent.git
cd study-agent
```

### 2. Setup Backend

```bash
# Tạo virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Setup environment variables
cp .env.example .env
# Edit .env và thêm API keys:
# - VISION_AGENT_API_KEY (Landing-AI)
# - OPENAI_API_KEY hoặc GOOGLE_API_KEY
# - OPENROUTER_API_KEY (optional)
```

### 3. Setup Frontend

```bash
cd frontend
npm install
```

### 4. Chạy ứng dụng

**Terminal 1 - Backend:**

```bash
cd backend
python main.py
# Server running at http://localhost:8000
```
hoặc
```bash
 python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload                                                                      
```

**Terminal 2 - Frontend:**

```bash
cd frontend
npm run dev
# App running at http://localhost:5173
```

### 5. Truy cập ứng dụng

Mở trình duyệt và truy cập: `http://localhost:5173`

## 📖 Hướng dẫn sử dụng

### 1. Upload tài liệu

1. Vào tab **Documents**
2. Click **Upload PDF**
3. Chọn file PDF của bạn
4. Đợi hệ thống process (OCR + indexing)

### 2. Chat với tài liệu

1. Vào tab **Chat**
2. Chọn document đã upload
3. Đặt câu hỏi về nội dung tài liệu
4. AI sẽ trả lời dựa trên context từ tài liệu

### 3. Generate slides

1. Vào tab **Slides**
2. Chọn document
3. Nhập title cho presentation
4. Click **Generate Slides**
5. Đợi hệ thống:
   - Tạo outline (Summarizer Agent)
   - Review outline (Reviewer Agent)
   - Generate PowerPoint (Slide Generator Agent)
6. Download file .pptx

## 🔧 Configuration

### Environment Variables

```bash
# LLM Provider (openai, google, openrouter)
LLM_PROVIDER="openrouter"

# API Keys
OPENAI_API_KEY="sk-..."
GOOGLE_API_KEY="AIza..."
OPENROUTER_API_KEY="sk-or-v1-..."
VISION_AGENT_API_KEY="..."  # Landing-AI ADE

# Models
OPENROUTER_MODEL="openai/gpt-4"
GEMINI_MODEL="models/gemini-2.0-flash"
OPENAI_MODEL="gpt-4o-mini"
```

### Landing-AI ADE Configuration

Landing-AI ADE được sử dụng cho:

- **Document Parsing**: Convert PDF sang markdown với chunks và grounding
- **Structured Extraction**: Extract title, key concepts, structured points
- **Image Detection**: Detect và locate visual content (figures, tables, flowcharts)

Chi tiết: [Landing-AI ADE Documentation](https://landing.ai/docs)

## 🤖 Multi-Agent System

### Document Agent

- **Nhiệm vụ**: Index và retrieve document content
- **Tools**: Landing-AI Processor, PDF Parser, Vector Store
- **Output**: Embedded chunks for RAG

### Summarizer Agent

- **Nhiệm vụ**: Tạo outline từ document
- **Input**: Document context từ vector store
- **Output**: Structured outline với title + bullets

### Reviewer Agent

- **Nhiệm vụ**: Review và đánh giá outline
- **Criteria**: Structure, content quality, clarity
- **Output**: Score (0-100) + feedback

### Slide Generator Agent

- **Nhiệm vụ**: Generate PowerPoint presentation
- **Features**:
  - Smart image matching với slide context
  - Multi-factor scoring (keywords + content + type + position)
  - Prevent duplicate images
  - Professional formatting

### QA Agent

- **Nhiệm vụ**: Answer questions về document
- **Method**: RAG (Retrieval Augmented Generation)
- **Output**: Answer + sources

## 🎨 Image Processing

### Visual Content Extraction

Hệ thống chỉ extract **visual content**, không extract text:

```python
VISUAL_CHUNK_TYPES = [
    "figure", "chunkFigure",  # Hình ảnh
    "table", "chunkTable",     # Bảng
    "flowchart",               # Sơ đồ
    "chunkCard",               # Cards
    "chunkScanCode"            # QR codes, barcodes
]
```

### Smart Image Matching

Multi-factor scoring để match ảnh với slide:

- **Keyword Score (30%)**: Overlap giữa slide keywords và image keywords
- **Content Score (40%)**: Keywords có trong image content
- **Type Score (20%)**: Ưu tiên tables và figures
- **Position Score (10%)**: Ảnh gần vị trí slide trong document

### Image Metadata Structure

```json
{
  "image_id": "img_1",
  "context": "Full markdown context from Landing-AI",
  "description": "Table showing architecture comparison",
  "page": 0,
  "type": "chunkTable",
  "keywords": ["architecture", "comparison", "model"],
  "relevance_score": 0.85,
  "used": false,
  "path": "./extracted_images/doc_xxx_img_1_p0.png"
}
```

## 🧪 Testing

### Test Image Improvements

```bash
python test_image_improvements.py
```

Tests:

- ✅ Visual content filtering (no text blocks)
- ✅ Metadata structure validation
- ✅ Smart matching algorithm
- ✅ No duplicate images

### API Testing

```bash
# Test document upload
curl -X POST "http://localhost:8000/api/documents/upload" \
  -F "file=@document.pdf"

# Test slide generation
curl -X POST "http://localhost:8000/api/slides/generate" \
  -H "Content-Type: application/json" \
  -d '{"doc_id": "doc_xxx", "title": "Presentation"}'
```

## 🐛 Troubleshooting

### Landing-AI API Key không hoạt động

```bash
# Check API key
echo $VISION_AGENT_API_KEY

# Test simple parse
python -c "
from dotenv import load_dotenv
load_dotenv()
from landingai_ade import LandingAIADE
client = LandingAIADE()
print('Connection OK')
"
```

### Images không xuất hiện trong slides

1. **Check metadata có `path` field không:**

   ```bash
   cat processed_documents/doc_xxx_result.json | grep "path"
   ```

2. **Re-process document:**

   - Delete file trong `processed_documents/`
   - Re-upload PDF

3. **Check extracted images:**
   ```bash
   ls extracted_images/
   ```

### ChromaDB lỗi

```bash
# Reset ChromaDB
rm -rf chroma_db/
# Re-upload documents
```

## 🔄 Workflow

### Document Processing Flow

```
PDF Upload
  └─> Landing-AI Parse (markdown + chunks + grounding)
      └─> Filter visual chunks (tables, figures, flowcharts)
          └─> Extract structured content (title, concepts, points)
              └─> Extract images from PDF regions
                  └─> Update metadata với image paths
                      └─> Embed chunks vào ChromaDB
```

### Slide Generation Flow

```
Generate Request
  └─> Summarizer: Create outline from document
      └─> Reviewer: Review outline (score + feedback)
          └─> [Loop if score < 70]
          └─> Slide Generator:
              └─> For each slide:
                  └─> Smart image matching
                      └─> Get top 3 relevant images
                          └─> Mark as used
                          └─> Add to PowerPoint
```

## 📚 Tech Stack

### Backend

- **FastAPI**: REST API framework
- **LangChain**: LLM orchestration
- **Landing-AI ADE**: Advanced OCR và document parsing
- **ChromaDB**: Vector database
- **PyMuPDF**: PDF processing
- **python-pptx**: PowerPoint generation

### Frontend

- **React**: UI framework
- **TypeScript**: Type safety
- **TanStack Query**: Data fetching
- **Tailwind CSS**: Styling
- **Vite**: Build tool

### AI/ML

- **OpenAI GPT-4**: Primary LLM
- **Google Gemini**: Alternative LLM
- **OpenRouter**: Multi-model proxy
- **Landing-AI DPT-2**: Document parsing
- **Embeddings**: OpenAI/Google for vector search

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repo
2. Create feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open Pull Request

## 📄 License

This project is licensed under the MIT License.

## 👥 Authors

- **Phat Nguyen Duc** - [GitHub](https://github.com/PhatNguyenduc)

## 🙏 Acknowledgments

- [Landing-AI](https://landing.ai) for amazing OCR technology
- [LangChain](https://www.langchain.com/) for LLM orchestration
- [FastAPI](https://fastapi.tiangolo.com/) for modern Python API
- [ChromaDB](https://www.trychroma.com/) for vector database

## 📞 Support

Nếu có vấn đề, vui lòng:

- Tạo [GitHub Issue](https://github.com/PhatNguyenduc/study-agent/issues)
- Email: your-email@example.com

---

Made with ❤️ by Phat Nguyen Duc
