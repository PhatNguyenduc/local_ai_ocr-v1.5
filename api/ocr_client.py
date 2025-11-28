# api/ocr_client.py
"""
OCR Client Library
Sử dụng để gọi Local AI OCR API từ các ứng dụng khác (như study-agent)
"""
import os
import base64
import requests
from typing import Optional, Dict, Any, List
from pathlib import Path


class LocalOCRClient:
    """
    Client để gọi Local AI OCR API
    
    Usage:
        client = LocalOCRClient("http://localhost:8001")
        
        # OCR single image
        result = client.ocr_image("path/to/image.png")
        print(result["text"])
        
        # OCR PDF
        result = client.ocr_pdf("path/to/document.pdf")
        print(result["combined_text"])
    """
    
    def __init__(self, base_url: str = None, timeout: int = 300):
        """
        Initialize OCR client.
        
        Args:
            base_url: OCR API server URL (default: from env or localhost:8001)
            timeout: Request timeout in seconds (default: 300 = 5 minutes for large files)
        """
        self.base_url = base_url or os.environ.get("OCR_API_URL", "http://localhost:8001")
        self.timeout = timeout
        
    def health_check(self) -> Dict[str, Any]:
        """Check if OCR service is healthy."""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            return {
                "status": "error",
                "ollama_connected": False,
                "error": str(e)
            }
    
    def is_available(self) -> bool:
        """Quick check if service is available."""
        health = self.health_check()
        return health.get("status") == "healthy"
    
    def list_models(self) -> List[str]:
        """Get list of available models."""
        try:
            response = requests.get(f"{self.base_url}/models", timeout=10)
            response.raise_for_status()
            return response.json().get("models", [])
        except:
            return []
    
    def ocr_image(
        self, 
        file_path: str,
        prompt: str = "markdown",
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform OCR on a single image file.
        
        Args:
            file_path: Path to image file
            prompt: Prompt type (ocr, free, markdown)
            model: Optional model override
            
        Returns:
            Dict with keys: status, text, processing_time, model, prompt_used
        """
        file_path = Path(file_path)
        if not file_path.exists():
            return {"status": "error", "error": f"File not found: {file_path}"}
        
        try:
            with open(file_path, "rb") as f:
                files = {"file": (file_path.name, f, self._get_mime_type(file_path))}
                data = {"prompt": prompt}
                if model:
                    data["model"] = model
                
                response = requests.post(
                    f"{self.base_url}/ocr",
                    files=files,
                    data=data,
                    timeout=self.timeout
                )
                response.raise_for_status()
                return response.json()
                
        except requests.RequestException as e:
            return {"status": "error", "error": str(e)}
    
    def ocr_image_bytes(
        self,
        image_bytes: bytes,
        filename: str = "image.png",
        prompt: str = "markdown",
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform OCR on image bytes.
        
        Args:
            image_bytes: Image data as bytes
            filename: Filename hint for MIME type detection
            prompt: Prompt type
            model: Optional model override
            
        Returns:
            OCR result dict
        """
        try:
            files = {"file": (filename, image_bytes, self._get_mime_type(Path(filename)))}
            data = {"prompt": prompt}
            if model:
                data["model"] = model
            
            response = requests.post(
                f"{self.base_url}/ocr",
                files=files,
                data=data,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
            
        except requests.RequestException as e:
            return {"status": "error", "error": str(e)}
    
    def ocr_image_base64(
        self,
        image_base64: str,
        prompt: str = "markdown",
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform OCR on base64 encoded image.
        
        Args:
            image_base64: Base64 encoded image string
            prompt: Prompt type
            model: Optional model override
            
        Returns:
            OCR result dict
        """
        try:
            data = {"image_base64": image_base64, "prompt": prompt}
            if model:
                data["model"] = model
            
            response = requests.post(
                f"{self.base_url}/ocr/base64",
                data=data,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
            
        except requests.RequestException as e:
            return {"status": "error", "error": str(e)}
    
    def ocr_pdf(
        self,
        file_path: str,
        prompt: str = "markdown",
        model: Optional[str] = None,
        start_page: int = 1,
        end_page: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Perform OCR on a PDF file.
        
        Args:
            file_path: Path to PDF file
            prompt: Prompt type
            model: Optional model override
            start_page: First page to process (1-indexed)
            end_page: Last page to process (default: all)
            
        Returns:
            Dict with keys: status, total_pages, pages, combined_text, 
                          total_processing_time, model, prompt_used
        """
        file_path = Path(file_path)
        if not file_path.exists():
            return {"status": "error", "error": f"File not found: {file_path}"}
        
        if not file_path.suffix.lower() == ".pdf":
            return {"status": "error", "error": "File must be a PDF"}
        
        try:
            with open(file_path, "rb") as f:
                files = {"file": (file_path.name, f, "application/pdf")}
                data = {
                    "prompt": prompt,
                    "start_page": start_page
                }
                if model:
                    data["model"] = model
                if end_page:
                    data["end_page"] = end_page
                
                response = requests.post(
                    f"{self.base_url}/ocr/pdf",
                    files=files,
                    data=data,
                    timeout=self.timeout
                )
                response.raise_for_status()
                return response.json()
                
        except requests.RequestException as e:
            return {"status": "error", "error": str(e)}
    
    def ocr_pdf_bytes(
        self,
        pdf_bytes: bytes,
        filename: str = "document.pdf",
        prompt: str = "markdown",
        model: Optional[str] = None,
        start_page: int = 1,
        end_page: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Perform OCR on PDF bytes.
        
        Args:
            pdf_bytes: PDF data as bytes
            filename: Filename for the upload
            prompt: Prompt type
            model: Optional model override
            start_page: First page to process
            end_page: Last page to process
            
        Returns:
            OCR result dict
        """
        try:
            files = {"file": (filename, pdf_bytes, "application/pdf")}
            data = {
                "prompt": prompt,
                "start_page": start_page
            }
            if model:
                data["model"] = model
            if end_page:
                data["end_page"] = end_page
            
            response = requests.post(
                f"{self.base_url}/ocr/pdf",
                files=files,
                data=data,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
            
        except requests.RequestException as e:
            return {"status": "error", "error": str(e)}
    
    def _get_mime_type(self, file_path: Path) -> str:
        """Get MIME type from file extension."""
        ext = file_path.suffix.lower()
        mime_types = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".bmp": "image/bmp",
            ".tiff": "image/tiff",
            ".tif": "image/tiff",
            ".webp": "image/webp",
            ".pdf": "application/pdf",
        }
        return mime_types.get(ext, "application/octet-stream")


# ============== Convenience Functions ==============
_default_client = None

def get_client(base_url: str = None) -> LocalOCRClient:
    """Get or create default client."""
    global _default_client
    if _default_client is None or base_url:
        _default_client = LocalOCRClient(base_url)
    return _default_client

def ocr_image(file_path: str, prompt: str = "markdown") -> str:
    """Quick OCR for image file. Returns text only."""
    result = get_client().ocr_image(file_path, prompt)
    if result.get("status") == "success":
        return result.get("text", "")
    raise Exception(result.get("error", "OCR failed"))

def ocr_pdf(file_path: str, prompt: str = "markdown") -> str:
    """Quick OCR for PDF file. Returns combined text."""
    result = get_client().ocr_pdf(file_path, prompt)
    if result.get("status") == "success":
        return result.get("combined_text", "")
    raise Exception(result.get("error", "OCR failed"))


# ============== CLI ==============
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python ocr_client.py <file_path> [prompt]")
        print("Prompts: ocr, free, markdown (default)")
        sys.exit(1)
    
    file_path = sys.argv[1]
    prompt = sys.argv[2] if len(sys.argv) > 2 else "markdown"
    
    client = LocalOCRClient()
    
    print(f"Checking OCR service...")
    if not client.is_available():
        print("❌ OCR service is not available. Make sure Docker is running.")
        sys.exit(1)
    
    print(f"✅ OCR service is healthy")
    print(f"📄 Processing: {file_path}")
    print(f"📝 Prompt: {prompt}")
    print("-" * 50)
    
    if file_path.lower().endswith(".pdf"):
        result = client.ocr_pdf(file_path, prompt)
        if result.get("status") == "success":
            print(result.get("combined_text", ""))
            print("-" * 50)
            print(f"⏱ Total time: {result.get('total_processing_time')}s")
            print(f"📑 Pages processed: {result.get('total_pages')}")
        else:
            print(f"❌ Error: {result.get('error')}")
    else:
        result = client.ocr_image(file_path, prompt)
        if result.get("status") == "success":
            print(result.get("text", ""))
            print("-" * 50)
            print(f"⏱ Time: {result.get('processing_time')}s")
        else:
            print(f"❌ Error: {result.get('error')}")
