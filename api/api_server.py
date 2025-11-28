# api/api_server.py
"""
Local AI OCR - Docker API Server
FastAPI server để cung cấp OCR service qua REST API
Tương thích với Study Agent - thay thế Landing-AI OCR
"""
import os
import io
import re
import time
import uuid
import base64
import tempfile
import hashlib
from pathlib import Path
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from ollama import Client
from PIL import Image
import fitz  # PyMuPDF

# ============== Configuration ==============
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://ollama:11434")
DEFAULT_MODEL = os.environ.get("OCR_MODEL", "minicpm-v:8b")
MAX_FILE_SIZE = int(os.environ.get("MAX_FILE_SIZE", 50 * 1024 * 1024))  # 50MB default
EXTRACTED_IMAGES_DIR = os.environ.get("EXTRACTED_IMAGES_DIR", "/app/extracted_images")
API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8001")

# Ensure extracted images directory exists
Path(EXTRACTED_IMAGES_DIR).mkdir(parents=True, exist_ok=True)

# Available prompts
PROMPTS = {
    "ocr": "OCR this image.",
    "free": "Free OCR.",
    "markdown": "<|grounding|>Convert the document to markdown.",
    "structured": """Analyze this document image and extract:
1. Main title or heading
2. Key concepts mentioned
3. Important points as bullet list
4. Any tables or structured data
Format as markdown.""",
}

# Visual chunk types (compatible with Landing-AI)
VISUAL_CHUNK_TYPES = [
    "figure", "chunkFigure",
    "table", "chunkTable", 
    "flowchart",
    "chunkCard",
    "chunkScanCode",
    "image", "diagram", "chart"
]

# ============== Models ==============
class OCRResponse(BaseModel):
    status: str
    text: str
    processing_time: float
    model: str
    prompt_used: str

class OCRPageResult(BaseModel):
    page: int
    text: str
    processing_time: float

class PDFOCRResponse(BaseModel):
    status: str
    total_pages: int
    pages: List[OCRPageResult]
    combined_text: str
    total_processing_time: float
    model: str
    prompt_used: str

class HealthResponse(BaseModel):
    status: str
    ollama_connected: bool
    model_loaded: str
    version: str

# Landing-AI compatible models
class ImageMetadata(BaseModel):
    image_id: str
    context: str
    description: str
    page: int
    type: str
    keywords: List[str]
    relevance_score: float = 0.0
    used: bool = False
    path: str
    url: str  # URL to access the image
    width: Optional[int] = None
    height: Optional[int] = None

class ChunkInfo(BaseModel):
    chunk_id: str
    type: str  # text, figure, table, etc.
    content: str
    page: int
    grounding: Optional[Dict[str, Any]] = None  # Bounding box info

class DocumentParseResponse(BaseModel):
    status: str
    doc_id: str
    markdown: str
    chunks: List[ChunkInfo]
    images: List[ImageMetadata]
    total_pages: int
    processing_time: float
    model: str

class ExtractImagesResponse(BaseModel):
    status: str
    doc_id: str
    images: List[ImageMetadata]
    total_images: int
    processing_time: float

class StructuredContent(BaseModel):
    title: Optional[str] = None
    key_concepts: List[str] = []
    points: List[str] = []
    tables: List[Dict[str, Any]] = []

class ProcessDocumentResponse(BaseModel):
    status: str
    doc_id: str
    markdown: str
    structured_content: StructuredContent
    chunks: List[ChunkInfo]
    images: List[ImageMetadata]
    total_pages: int
    processing_time: float
    model: str

# ============== Image Processing ==============
# Increase Pillow's limit to handle large files
Image.MAX_IMAGE_PIXELS = None

def get_image_bytes(file_content: bytes, filename: str) -> bytes:
    """Convert image to standard RGB PNG byte stream."""
    try:
        img = Image.open(io.BytesIO(file_content))
        
        # Convert transparent backgrounds to white
        if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
            img = img.convert('RGBA')
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[-1])
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Export to standard PNG bytes
        img_buffer = io.BytesIO()
        img.save(img_buffer, format='PNG')
        return img_buffer.getvalue()
        
    except Exception as e:
        print(f"PIL failed to process {filename}: {e}")
        # Return original bytes as fallback
        return file_content

def extract_pdf_page_bytes(pdf_content: bytes, page_index: int, target_dpi: int = 144) -> bytes:
    """Extract a single page from PDF as PNG bytes."""
    doc = fitz.open(stream=pdf_content, filetype="pdf")
    page = doc.load_page(page_index)
    
    # Keep dimensions reasonable (prevent malloc errors)
    MAX_DIM = 3000
    
    rect = page.rect
    width, height = rect.width, rect.height
    
    # Calculate zoom based on DPI
    zoom = target_dpi / 72.0
    
    # Scale down if too large
    if (width * zoom > MAX_DIM) or (height * zoom > MAX_DIM):
        zoom = MAX_DIM / max(width, height)
    
    zoom = max(zoom, 0.5)
    matrix = fitz.Matrix(zoom, zoom)
    
    # Render to pixmap (white background)
    pix = page.get_pixmap(matrix=matrix, alpha=False)
    img_bytes = pix.tobytes("png")
    
    doc.close()
    return img_bytes

def get_pdf_page_count(pdf_content: bytes) -> int:
    """Get the number of pages in a PDF."""
    try:
        doc = fitz.open(stream=pdf_content, filetype="pdf")
        count = len(doc)
        doc.close()
        return count
    except:
        return 0

def extract_images_from_pdf(pdf_content: bytes, doc_id: str, min_size: int = 50) -> List[ImageMetadata]:
    """
    Extract all images from PDF and save as JPG files.
    Returns metadata for each extracted image.
    """
    images = []
    doc = fitz.open(stream=pdf_content, filetype="pdf")
    
    # Create doc-specific directory
    doc_dir = Path(EXTRACTED_IMAGES_DIR) / doc_id
    doc_dir.mkdir(parents=True, exist_ok=True)
    
    image_counter = 0
    
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        
        # Method 1: Extract embedded images
        image_list = page.get_images(full=True)
        
        for img_index, img_info in enumerate(image_list):
            try:
                xref = img_info[0]
                base_image = doc.extract_image(xref)
                
                if base_image:
                    image_bytes = base_image["image"]
                    
                    # Convert to PIL Image
                    pil_img = Image.open(io.BytesIO(image_bytes))
                    
                    # Skip small images (likely icons)
                    if pil_img.width < min_size or pil_img.height < min_size:
                        continue
                    
                    # Convert to RGB if needed
                    if pil_img.mode in ('RGBA', 'LA', 'P'):
                        background = Image.new('RGB', pil_img.size, (255, 255, 255))
                        if pil_img.mode == 'P':
                            pil_img = pil_img.convert('RGBA')
                        if pil_img.mode in ('RGBA', 'LA'):
                            try:
                                background.paste(pil_img, mask=pil_img.split()[-1] if pil_img.mode == 'RGBA' else None)
                            except:
                                background.paste(pil_img)
                            pil_img = background
                    elif pil_img.mode != 'RGB':
                        pil_img = pil_img.convert('RGB')
                    
                    # Save as JPG
                    image_counter += 1
                    filename = f"{doc_id}_img_{image_counter}_p{page_num + 1}.jpg"
                    filepath = doc_dir / filename
                    
                    pil_img.save(filepath, "JPEG", quality=90)
                    
                    # Create metadata
                    image_meta = ImageMetadata(
                        image_id=f"img_{image_counter}",
                        context=f"Image extracted from page {page_num + 1}",
                        description=f"Embedded image {img_index + 1} from page {page_num + 1}",
                        page=page_num,
                        type="figure",
                        keywords=[],
                        relevance_score=0.0,
                        used=False,
                        path=str(filepath),
                        url=f"{API_BASE_URL}/images/{doc_id}/{filename}",
                        width=pil_img.width,
                        height=pil_img.height
                    )
                    images.append(image_meta)
                    
            except Exception as e:
                print(f"Error extracting image {img_index} from page {page_num}: {e}")
                continue
    
    doc.close()
    return images

def extract_page_as_jpg(pdf_content: bytes, page_index: int, doc_id: str, dpi: int = 150) -> ImageMetadata:
    """Extract a single PDF page as JPG image."""
    doc = fitz.open(stream=pdf_content, filetype="pdf")
    page = doc.load_page(page_index)
    
    # Render page
    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=matrix, alpha=False)
    
    # Convert to PIL Image
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    
    # Create directory and save
    doc_dir = Path(EXTRACTED_IMAGES_DIR) / doc_id
    doc_dir.mkdir(parents=True, exist_ok=True)
    
    filename = f"{doc_id}_page_{page_index + 1}.jpg"
    filepath = doc_dir / filename
    img.save(filepath, "JPEG", quality=90)
    
    doc.close()
    
    return ImageMetadata(
        image_id=f"page_{page_index + 1}",
        context=f"Full page {page_index + 1} render",
        description=f"Page {page_index + 1} rendered as image",
        page=page_index,
        type="page",
        keywords=[],
        relevance_score=0.0,
        used=False,
        path=str(filepath),
        url=f"{API_BASE_URL}/images/{doc_id}/{filename}",
        width=pix.width,
        height=pix.height
    )

def extract_keywords_from_text(text: str) -> List[str]:
    """Extract keywords from text for image matching."""
    # Remove markdown formatting
    clean_text = re.sub(r'[#*_`\[\](){}]', ' ', text)
    
    # Split into words and filter
    words = clean_text.lower().split()
    
    # Remove common stop words
    stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 
                  'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
                  'would', 'could', 'should', 'may', 'might', 'must', 'shall',
                  'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from',
                  'as', 'into', 'through', 'during', 'before', 'after', 'above',
                  'below', 'between', 'under', 'again', 'further', 'then', 'once',
                  'and', 'but', 'or', 'nor', 'so', 'yet', 'both', 'either',
                  'neither', 'not', 'only', 'own', 'same', 'than', 'too', 'very',
                  'can', 'just', 'should', 'now', 'this', 'that', 'these', 'those'}
    
    keywords = []
    for word in words:
        word = re.sub(r'[^\w]', '', word)
        if len(word) > 2 and word not in stop_words:
            keywords.append(word)
    
    return list(dict.fromkeys(keywords))[:20]

def parse_structured_content(markdown_text: str) -> StructuredContent:
    """Parse markdown text to extract structured content."""
    content = StructuredContent()
    
    lines = markdown_text.split('\n')
    
    for line in lines:
        line = line.strip()
        
        # Extract title (first heading)
        if line.startswith('#') and not content.title:
            content.title = re.sub(r'^#+\s*', '', line)
        
        # Extract bullet points
        elif line.startswith(('- ', '* ', '• ')):
            point = re.sub(r'^[-*•]\s*', '', line)
            if point:
                content.points.append(point)
        
        # Extract numbered items
        elif re.match(r'^\d+[\.\)]\s+', line):
            point = re.sub(r'^\d+[\.\)]\s+', '', line)
            if point:
                content.points.append(point)
    
    # Extract key concepts (words in bold or italic)
    bold_matches = re.findall(r'\*\*([^*]+)\*\*', markdown_text)
    italic_matches = re.findall(r'\*([^*]+)\*', markdown_text)
    content.key_concepts = list(set(bold_matches + italic_matches))[:10]
    
    return content

# ============== OCR Engine ==============
def perform_ocr(client: Client, model_name: str, prompt: str, image_bytes: bytes) -> str:
    """Perform OCR on image bytes using Ollama."""
    response = client.chat(
        model=model_name,
        messages=[{
            'role': 'user',
            'content': prompt,
            'images': [image_bytes]
        }],
        options={
            "temperature": 0.0,
            "num_predict": 8192,
            "num_ctx": 8192,
            "repeat_last_n": 256,
            "repeat_penalty": 1.2,
        },
        stream=False
    )
    
    return response.get('message', {}).get('content', '')

# ============== Lifespan ==============
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize Ollama client on startup."""
    print(f"🚀 Starting Local AI OCR API Server...")
    print(f"📡 Connecting to Ollama at: {OLLAMA_HOST}")
    
    app.state.ollama_client = Client(host=OLLAMA_HOST)
    
    # Test connection
    try:
        app.state.ollama_client.list()
        print(f"✅ Connected to Ollama successfully")
    except Exception as e:
        print(f"⚠️ Warning: Could not connect to Ollama: {e}")
    
    yield
    
    print("👋 Shutting down OCR API Server...")

# ============== FastAPI App ==============
app = FastAPI(
    title="Local AI OCR API",
    description="""
REST API for local OCR using Ollama + Vision Language Models.
Compatible with Study Agent - replaces Landing-AI OCR.

## Features
- OCR single images (PNG, JPG, TIFF)
- OCR PDF files (all pages or range)
- Extract images from PDF as JPG
- Landing-AI compatible document parsing
- Structured content extraction
    """,
    version="2.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve extracted images
try:
    Path(EXTRACTED_IMAGES_DIR).mkdir(parents=True, exist_ok=True)
    app.mount("/images", StaticFiles(directory=EXTRACTED_IMAGES_DIR), name="images")
except Exception as e:
    print(f"Warning: Could not mount images directory: {e}")

# ============== Endpoints ==============
@app.get("/", response_model=dict)
async def root():
    """Root endpoint with API info."""
    return {
        "service": "Local AI OCR API",
        "version": "2.0.0",
        "description": "Landing-AI compatible OCR service for Study Agent",
        "endpoints": {
            "Basic": {
                "/health": "Health check",
                "/models": "List available models",
            },
            "OCR": {
                "/ocr": "OCR single image (POST)",
                "/ocr/pdf": "OCR PDF file (POST)",
                "/ocr/base64": "OCR from base64 image (POST)",
            },
            "Document Processing (Study Agent Compatible)": {
                "/parse": "Parse document to markdown + chunks (POST)",
                "/extract-images": "Extract images from PDF as JPG (POST)",
                "/process-document": "Full document processing (POST)",
            },
            "Images": {
                "/images/{doc_id}/{filename}": "Get extracted image (GET)",
            }
        }
    }

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Check service health and Ollama connection."""
    client = app.state.ollama_client
    ollama_connected = False
    model_loaded = "none"
    
    try:
        response = client.list()
        ollama_connected = True
        
        models = response.get('models', [])
        for m in models:
            name = m.get('name', '')
            if DEFAULT_MODEL in name:
                model_loaded = name
                break
    except Exception as e:
        print(f"Health check error: {e}")
    
    return HealthResponse(
        status="healthy" if ollama_connected else "degraded",
        ollama_connected=ollama_connected,
        model_loaded=model_loaded,
        version="2.0.0"
    )

@app.get("/models")
async def list_models():
    """List available Ollama models."""
    client = app.state.ollama_client
    
    try:
        response = client.list()
        models = response.get('models', [])
        return {
            "status": "success",
            "models": [m.get('name') for m in models],
            "default_model": DEFAULT_MODEL
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Cannot connect to Ollama: {e}")

@app.post("/ocr", response_model=OCRResponse)
async def ocr_image(
    file: UploadFile = File(..., description="Image file (PNG, JPG, TIFF, etc.)"),
    prompt: str = Form(default="markdown", description="Prompt type: ocr, free, markdown"),
    model: Optional[str] = Form(default=None, description="Model to use (default: from env)")
):
    """
    Perform OCR on a single image file.
    
    - **file**: Image file to OCR
    - **prompt**: Type of OCR prompt (ocr, free, markdown)
    - **model**: Optional model override
    """
    start_time = time.time()
    
    # Validate file size
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"File too large. Max size: {MAX_FILE_SIZE} bytes")
    
    # Get prompt text
    prompt_text = PROMPTS.get(prompt, PROMPTS["markdown"])
    
    # Get model
    model_name = model or DEFAULT_MODEL
    
    # Process image
    try:
        image_bytes = get_image_bytes(content, file.filename)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Cannot process image: {e}")
    
    # Perform OCR
    try:
        client = app.state.ollama_client
        text = perform_ocr(client, model_name, prompt_text, image_bytes)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"OCR failed: {e}")
    
    processing_time = time.time() - start_time
    
    return OCRResponse(
        status="success",
        text=text,
        processing_time=round(processing_time, 2),
        model=model_name,
        prompt_used=prompt
    )

@app.post("/ocr/pdf", response_model=PDFOCRResponse)
async def ocr_pdf(
    file: UploadFile = File(..., description="PDF file"),
    prompt: str = Form(default="markdown", description="Prompt type: ocr, free, markdown"),
    model: Optional[str] = Form(default=None, description="Model to use"),
    start_page: int = Form(default=1, description="Start page (1-indexed)"),
    end_page: Optional[int] = Form(default=None, description="End page (default: all)")
):
    """
    Perform OCR on a PDF file (all pages or range).
    
    - **file**: PDF file to OCR
    - **prompt**: Type of OCR prompt
    - **model**: Optional model override
    - **start_page**: First page to process (1-indexed)
    - **end_page**: Last page to process (default: all pages)
    """
    total_start_time = time.time()
    
    # Validate file
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"File too large. Max size: {MAX_FILE_SIZE} bytes")
    
    # Get page count
    total_pages = get_pdf_page_count(content)
    if total_pages == 0:
        raise HTTPException(status_code=400, detail="Cannot read PDF or PDF is empty")
    
    # Validate page range
    start_idx = max(0, start_page - 1)
    end_idx = total_pages if end_page is None else min(end_page, total_pages)
    
    if start_idx >= end_idx:
        raise HTTPException(status_code=400, detail="Invalid page range")
    
    # Get prompt and model
    prompt_text = PROMPTS.get(prompt, PROMPTS["markdown"])
    model_name = model or DEFAULT_MODEL
    client = app.state.ollama_client
    
    # Process each page
    pages_result = []
    combined_texts = []
    
    for page_idx in range(start_idx, end_idx):
        page_start = time.time()
        
        try:
            # Extract page as image
            page_bytes = extract_pdf_page_bytes(content, page_idx)
            
            # OCR the page
            text = perform_ocr(client, model_name, prompt_text, page_bytes)
            
            page_time = time.time() - page_start
            
            pages_result.append(OCRPageResult(
                page=page_idx + 1,
                text=text,
                processing_time=round(page_time, 2)
            ))
            combined_texts.append(f"--- Page {page_idx + 1} ---\n{text}")
            
        except Exception as e:
            pages_result.append(OCRPageResult(
                page=page_idx + 1,
                text=f"[Error: {e}]",
                processing_time=0
            ))
    
    total_time = time.time() - total_start_time
    
    return PDFOCRResponse(
        status="success",
        total_pages=total_pages,
        pages=pages_result,
        combined_text="\n\n".join(combined_texts),
        total_processing_time=round(total_time, 2),
        model=model_name,
        prompt_used=prompt
    )

@app.post("/ocr/base64")
async def ocr_base64(
    image_base64: str = Form(..., description="Base64 encoded image"),
    prompt: str = Form(default="markdown"),
    model: Optional[str] = Form(default=None)
):
    """OCR from base64 encoded image."""
    import base64
    
    start_time = time.time()
    
    try:
        # Decode base64
        image_bytes = base64.b64decode(image_base64)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid base64: {e}")
    
    # Process
    prompt_text = PROMPTS.get(prompt, PROMPTS["markdown"])
    model_name = model or DEFAULT_MODEL
    
    try:
        processed_bytes = get_image_bytes(image_bytes, "base64_image")
        client = app.state.ollama_client
        text = perform_ocr(client, model_name, prompt_text, processed_bytes)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"OCR failed: {e}")
    
    return {
        "status": "success",
        "text": text,
        "processing_time": round(time.time() - start_time, 2),
        "model": model_name
    }

# ============== Study Agent Compatible Endpoints ==============
@app.post("/parse", response_model=DocumentParseResponse)
async def parse_document(
    file: UploadFile = File(..., description="PDF or image file"),
    model: Optional[str] = Form(default=None, description="Model to use"),
    extract_images: bool = Form(default=True, description="Extract images from PDF")
):
    """
    Parse document and return markdown + chunks (Landing-AI compatible).
    This endpoint is designed to replace Landing-AI ADE in Study Agent.
    """
    start_time = time.time()
    
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"File too large")
    
    # Generate document ID
    content_hash = hashlib.md5(content).hexdigest()[:8]
    doc_id = f"doc_{content_hash}_{int(time.time())}"
    
    model_name = model or DEFAULT_MODEL
    client = app.state.ollama_client
    prompt_text = PROMPTS["markdown"]
    
    is_pdf = file.filename.lower().endswith('.pdf')
    
    chunks = []
    all_text = []
    images = []
    total_pages = 1
    
    if is_pdf:
        total_pages = get_pdf_page_count(content)
        
        # Extract images first
        if extract_images:
            images = extract_images_from_pdf(content, doc_id)
        
        # OCR each page
        for page_idx in range(total_pages):
            try:
                page_bytes = extract_pdf_page_bytes(content, page_idx)
                page_text = perform_ocr(client, model_name, prompt_text, page_bytes)
                
                # Extract keywords for image matching
                keywords = extract_keywords_from_text(page_text)
                
                # Update image keywords for this page
                for img in images:
                    if img.page == page_idx:
                        img.keywords = keywords
                
                # Create chunk
                chunk = ChunkInfo(
                    chunk_id=f"chunk_{page_idx + 1}",
                    type="text",
                    content=page_text,
                    page=page_idx,
                    grounding={"page": page_idx + 1}
                )
                chunks.append(chunk)
                all_text.append(f"## Page {page_idx + 1}\n\n{page_text}")
                
            except Exception as e:
                print(f"Error processing page {page_idx}: {e}")
                chunks.append(ChunkInfo(
                    chunk_id=f"chunk_{page_idx + 1}",
                    type="error",
                    content=f"Error: {e}",
                    page=page_idx
                ))
    else:
        # Single image
        try:
            image_bytes = get_image_bytes(content, file.filename)
            text = perform_ocr(client, model_name, prompt_text, image_bytes)
            
            chunks.append(ChunkInfo(
                chunk_id="chunk_1",
                type="text",
                content=text,
                page=0
            ))
            all_text.append(text)
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"OCR failed: {e}")
    
    processing_time = time.time() - start_time
    
    return DocumentParseResponse(
        status="success",
        doc_id=doc_id,
        markdown="\n\n".join(all_text),
        chunks=chunks,
        images=images,
        total_pages=total_pages,
        processing_time=round(processing_time, 2),
        model=model_name
    )

@app.post("/extract-images", response_model=ExtractImagesResponse)
async def extract_images_endpoint(
    file: UploadFile = File(..., description="PDF file"),
    include_pages: bool = Form(default=False, description="Also extract each page as JPG"),
    dpi: int = Form(default=150, description="DPI for page rendering")
):
    """
    Extract all images from PDF and save as JPG files.
    Returns URLs to access the extracted images.
    """
    start_time = time.time()
    
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"File too large")
    
    # Generate document ID
    content_hash = hashlib.md5(content).hexdigest()[:8]
    doc_id = f"doc_{content_hash}_{int(time.time())}"
    
    # Extract embedded images
    images = extract_images_from_pdf(content, doc_id)
    
    # Optionally extract each page as image
    if include_pages:
        total_pages = get_pdf_page_count(content)
        for page_idx in range(total_pages):
            try:
                page_img = extract_page_as_jpg(content, page_idx, doc_id, dpi)
                images.append(page_img)
            except Exception as e:
                print(f"Error extracting page {page_idx}: {e}")
    
    processing_time = time.time() - start_time
    
    return ExtractImagesResponse(
        status="success",
        doc_id=doc_id,
        images=images,
        total_images=len(images),
        processing_time=round(processing_time, 2)
    )

@app.post("/process-document", response_model=ProcessDocumentResponse)
async def process_document(
    file: UploadFile = File(..., description="PDF or image file"),
    model: Optional[str] = Form(default=None, description="Model to use"),
    extract_images: bool = Form(default=True, description="Extract images"),
    extract_structured: bool = Form(default=True, description="Extract structured content")
):
    """
    Full document processing for Study Agent integration.
    - OCR all pages
    - Extract images as JPG
    - Parse structured content (title, concepts, points)
    """
    start_time = time.time()
    
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"File too large")
    
    content_hash = hashlib.md5(content).hexdigest()[:8]
    doc_id = f"doc_{content_hash}_{int(time.time())}"
    
    model_name = model or DEFAULT_MODEL
    client = app.state.ollama_client
    
    is_pdf = file.filename.lower().endswith('.pdf')
    
    chunks = []
    all_text = []
    images = []
    total_pages = 1
    
    if is_pdf:
        total_pages = get_pdf_page_count(content)
        
        if extract_images:
            images = extract_images_from_pdf(content, doc_id)
        
        # Use structured prompt for better extraction
        prompt_text = PROMPTS["structured"] if extract_structured else PROMPTS["markdown"]
        
        for page_idx in range(total_pages):
            try:
                page_bytes = extract_pdf_page_bytes(content, page_idx)
                page_text = perform_ocr(client, model_name, prompt_text, page_bytes)
                
                keywords = extract_keywords_from_text(page_text)
                
                for img in images:
                    if img.page == page_idx:
                        img.keywords = keywords
                
                chunk = ChunkInfo(
                    chunk_id=f"chunk_{page_idx + 1}",
                    type="text",
                    content=page_text,
                    page=page_idx,
                    grounding={"page": page_idx + 1}
                )
                chunks.append(chunk)
                all_text.append(page_text)
                
            except Exception as e:
                print(f"Error processing page {page_idx}: {e}")
    else:
        try:
            image_bytes = get_image_bytes(content, file.filename)
            prompt_text = PROMPTS["structured"] if extract_structured else PROMPTS["markdown"]
            text = perform_ocr(client, model_name, prompt_text, image_bytes)
            
            chunks.append(ChunkInfo(
                chunk_id="chunk_1",
                type="text",
                content=text,
                page=0
            ))
            all_text.append(text)
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"OCR failed: {e}")
    
    # Parse structured content from combined text
    combined_text = "\n\n".join(all_text)
    structured_content = parse_structured_content(combined_text)
    
    processing_time = time.time() - start_time
    
    return ProcessDocumentResponse(
        status="success",
        doc_id=doc_id,
        markdown=combined_text,
        structured_content=structured_content,
        chunks=chunks,
        images=images,
        total_pages=total_pages,
        processing_time=round(processing_time, 2),
        model=model_name
    )

@app.get("/images/{doc_id}/{filename}")
async def get_image(doc_id: str, filename: str):
    """Get extracted image by doc_id and filename."""
    filepath = Path(EXTRACTED_IMAGES_DIR) / doc_id / filename
    
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    
    return FileResponse(filepath, media_type="image/jpeg")

@app.delete("/images/{doc_id}")
async def delete_document_images(doc_id: str):
    """Delete all extracted images for a document."""
    import shutil
    
    doc_dir = Path(EXTRACTED_IMAGES_DIR) / doc_id
    
    if not doc_dir.exists():
        raise HTTPException(status_code=404, detail="Document not found")
    
    try:
        shutil.rmtree(doc_dir)
        return {"status": "success", "message": f"Deleted images for {doc_id}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete: {e}")

# ============== Run Server ==============
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8001,
        reload=True
    )
