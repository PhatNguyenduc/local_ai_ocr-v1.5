# api/study_agent_client.py
"""
Local AI OCR Client for Study Agent Integration
Thay thế Landing-AI ADE trong Study Agent

Example usage:
    from study_agent_client import LocalOCRClient
    
    client = LocalOCRClient(base_url="http://localhost:8001")
    
    # Parse document (Landing-AI compatible)
    result = client.parse_document("document.pdf")
    print(result['markdown'])
    print(result['images'])
    
    # Extract images only
    images = client.extract_images("document.pdf")
    for img in images:
        print(f"Image: {img['url']}")
"""
import os
import json
import requests
from pathlib import Path
from typing import Optional, List, Dict, Any, BinaryIO
from dataclasses import dataclass


@dataclass
class ImageMetadata:
    """Metadata for extracted image."""
    image_id: str
    context: str
    description: str
    page: int
    type: str
    keywords: List[str]
    relevance_score: float
    used: bool
    path: str
    url: str
    width: Optional[int] = None
    height: Optional[int] = None


@dataclass
class ChunkInfo:
    """Chunk information from document parsing."""
    chunk_id: str
    type: str
    content: str
    page: int
    grounding: Optional[Dict[str, Any]] = None


@dataclass
class StructuredContent:
    """Structured content extracted from document."""
    title: Optional[str] = None
    key_concepts: List[str] = None
    points: List[str] = None
    tables: List[Dict[str, Any]] = None


class LocalOCRClient:
    """
    Client for Local AI OCR API.
    Drop-in replacement for Landing-AI ADE in Study Agent.
    """
    
    def __init__(
        self, 
        base_url: str = "http://localhost:8001",
        timeout: int = 300  # 5 minutes default for large PDFs
    ):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self._session = requests.Session()
    
    def health_check(self) -> Dict[str, Any]:
        """Check API health status."""
        response = self._session.get(f"{self.base_url}/health", timeout=10)
        response.raise_for_status()
        return response.json()
    
    def list_models(self) -> List[str]:
        """List available OCR models."""
        response = self._session.get(f"{self.base_url}/models", timeout=10)
        response.raise_for_status()
        return response.json().get('models', [])
    
    def ocr_image(
        self, 
        file_path: str,
        prompt: str = "markdown",
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        OCR a single image file.
        
        Args:
            file_path: Path to image file
            prompt: Prompt type (ocr, free, markdown, structured)
            model: Optional model override
            
        Returns:
            Dict with 'text', 'processing_time', 'model'
        """
        with open(file_path, 'rb') as f:
            files = {'file': (Path(file_path).name, f)}
            data = {'prompt': prompt}
            if model:
                data['model'] = model
            
            response = self._session.post(
                f"{self.base_url}/ocr",
                files=files,
                data=data,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
    
    def ocr_pdf(
        self,
        file_path: str,
        prompt: str = "markdown",
        model: Optional[str] = None,
        start_page: int = 1,
        end_page: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        OCR a PDF file.
        
        Args:
            file_path: Path to PDF file
            prompt: Prompt type
            model: Optional model override
            start_page: Start page (1-indexed)
            end_page: End page (default: all)
            
        Returns:
            Dict with 'pages', 'combined_text', 'total_pages', etc.
        """
        with open(file_path, 'rb') as f:
            files = {'file': (Path(file_path).name, f)}
            data = {
                'prompt': prompt,
                'start_page': start_page
            }
            if model:
                data['model'] = model
            if end_page:
                data['end_page'] = end_page
            
            response = self._session.post(
                f"{self.base_url}/ocr/pdf",
                files=files,
                data=data,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
    
    def parse_document(
        self,
        file_path: str,
        model: Optional[str] = None,
        extract_images: bool = True
    ) -> Dict[str, Any]:
        """
        Parse document (Landing-AI ADE compatible).
        
        This is the main method to replace Landing-AI in Study Agent.
        Returns markdown, chunks, and extracted images.
        
        Args:
            file_path: Path to PDF or image file
            model: Optional model override
            extract_images: Whether to extract images from PDF
            
        Returns:
            Dict with:
                - doc_id: Document identifier
                - markdown: Full document as markdown
                - chunks: List of ChunkInfo
                - images: List of ImageMetadata
                - total_pages: Number of pages
                - processing_time: Time in seconds
        """
        with open(file_path, 'rb') as f:
            files = {'file': (Path(file_path).name, f)}
            data = {'extract_images': str(extract_images).lower()}
            if model:
                data['model'] = model
            
            response = self._session.post(
                f"{self.base_url}/parse",
                files=files,
                data=data,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
    
    def extract_images(
        self,
        file_path: str,
        include_pages: bool = False,
        dpi: int = 150
    ) -> List[Dict[str, Any]]:
        """
        Extract images from PDF as JPG files.
        
        Args:
            file_path: Path to PDF file
            include_pages: Also extract each page as JPG
            dpi: DPI for page rendering
            
        Returns:
            List of ImageMetadata dicts
        """
        with open(file_path, 'rb') as f:
            files = {'file': (Path(file_path).name, f)}
            data = {
                'include_pages': str(include_pages).lower(),
                'dpi': dpi
            }
            
            response = self._session.post(
                f"{self.base_url}/extract-images",
                files=files,
                data=data,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json().get('images', [])
    
    def process_document(
        self,
        file_path: str,
        model: Optional[str] = None,
        extract_images: bool = True,
        extract_structured: bool = True
    ) -> Dict[str, Any]:
        """
        Full document processing for Study Agent.
        
        Args:
            file_path: Path to PDF or image file
            model: Optional model override
            extract_images: Whether to extract images
            extract_structured: Whether to extract structured content
            
        Returns:
            Dict with:
                - doc_id: Document identifier
                - markdown: Full document as markdown
                - structured_content: StructuredContent (title, concepts, points)
                - chunks: List of ChunkInfo
                - images: List of ImageMetadata
                - total_pages: Number of pages
        """
        with open(file_path, 'rb') as f:
            files = {'file': (Path(file_path).name, f)}
            data = {
                'extract_images': str(extract_images).lower(),
                'extract_structured': str(extract_structured).lower()
            }
            if model:
                data['model'] = model
            
            response = self._session.post(
                f"{self.base_url}/process-document",
                files=files,
                data=data,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
    
    def download_image(
        self,
        doc_id: str,
        filename: str,
        save_path: str
    ) -> str:
        """
        Download an extracted image.
        
        Args:
            doc_id: Document ID
            filename: Image filename
            save_path: Path to save the image
            
        Returns:
            Path to saved image
        """
        response = self._session.get(
            f"{self.base_url}/images/{doc_id}/{filename}",
            timeout=30
        )
        response.raise_for_status()
        
        with open(save_path, 'wb') as f:
            f.write(response.content)
        
        return save_path
    
    def delete_document_images(self, doc_id: str) -> bool:
        """
        Delete all extracted images for a document.
        
        Args:
            doc_id: Document ID
            
        Returns:
            True if successful
        """
        response = self._session.delete(
            f"{self.base_url}/images/{doc_id}",
            timeout=10
        )
        response.raise_for_status()
        return True
    
    def close(self):
        """Close the session."""
        self._session.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# ============== Landing-AI ADE Compatible Wrapper ==============
class LandingAIADEWrapper:
    """
    Wrapper to make Local OCR Client compatible with Landing-AI ADE interface.
    Use this as drop-in replacement in Study Agent.
    
    Example:
        # Instead of:
        # from landingai_ade import LandingAIADE
        # client = LandingAIADE()
        
        # Use:
        from study_agent_client import LandingAIADEWrapper
        client = LandingAIADEWrapper(base_url="http://localhost:8001")
        
        # Same interface as Landing-AI
        result = client.parse(file_path)
    """
    
    def __init__(self, base_url: str = "http://localhost:8001"):
        self.client = LocalOCRClient(base_url=base_url)
    
    def parse(
        self,
        file_path: str,
        extract_images: bool = True,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Parse document (Landing-AI compatible interface).
        
        Returns format compatible with Landing-AI ADE response.
        """
        result = self.client.parse_document(
            file_path=file_path,
            extract_images=extract_images,
            **kwargs
        )
        
        # Transform to Landing-AI format
        return {
            'markdown': result['markdown'],
            'chunks': [
                {
                    'chunk_id': c['chunk_id'],
                    'type': c['type'],
                    'text': c['content'],
                    'grounding': c.get('grounding', {})
                }
                for c in result['chunks']
            ],
            'images': result['images'],
            'metadata': {
                'doc_id': result['doc_id'],
                'total_pages': result['total_pages'],
                'processing_time': result['processing_time']
            }
        }
    
    def extract_structured(
        self,
        file_path: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Extract structured content (Landing-AI compatible).
        """
        result = self.client.process_document(
            file_path=file_path,
            extract_structured=True,
            **kwargs
        )
        
        return {
            'title': result['structured_content'].get('title'),
            'key_concepts': result['structured_content'].get('key_concepts', []),
            'points': result['structured_content'].get('points', []),
            'tables': result['structured_content'].get('tables', [])
        }


# ============== CLI Testing ==============
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python study_agent_client.py <pdf_file>")
        print("       python study_agent_client.py <pdf_file> --extract-images")
        sys.exit(1)
    
    file_path = sys.argv[1]
    extract_images_only = "--extract-images" in sys.argv
    
    client = LocalOCRClient()
    
    # Check health
    print("Checking API health...")
    health = client.health_check()
    print(f"Status: {health['status']}")
    print(f"Model: {health['model_loaded']}")
    
    if extract_images_only:
        print(f"\nExtracting images from: {file_path}")
        images = client.extract_images(file_path, include_pages=True)
        print(f"Extracted {len(images)} images:")
        for img in images:
            print(f"  - {img['image_id']}: {img['url']}")
    else:
        print(f"\nProcessing document: {file_path}")
        result = client.process_document(file_path)
        
        print(f"\nDocument ID: {result['doc_id']}")
        print(f"Total Pages: {result['total_pages']}")
        print(f"Processing Time: {result['processing_time']}s")
        print(f"Images Extracted: {len(result['images'])}")
        
        if result['structured_content'].get('title'):
            print(f"\nTitle: {result['structured_content']['title']}")
        
        if result['structured_content'].get('key_concepts'):
            print(f"\nKey Concepts:")
            for concept in result['structured_content']['key_concepts'][:5]:
                print(f"  - {concept}")
        
        print(f"\nMarkdown Preview (first 500 chars):")
        print(result['markdown'][:500])
