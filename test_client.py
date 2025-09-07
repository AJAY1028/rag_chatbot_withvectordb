import requests
import json
import os

# Base URL for your API
BASE_URL = "http://localhost:8000"

def test_upload_and_analyze():
    """Test uploading a document and then analyzing it"""
    
    # Step 1: Create a test document
    test_content = """
    This is a sample document about machine learning.
    
    Machine learning is a subset of artificial intelligence that enables computers 
    to learn and improve from experience without being explicitly programmed. 
    
    Key concepts include:
    - Supervised Learning: Learning with labeled data
    - Unsupervised Learning: Finding patterns in unlabeled data  
    - Neural Networks: Computing systems inspired by biological neural networks
    - Deep Learning: Multi-layered neural networks for complex pattern recognition
    
    Applications include image recognition, natural language processing, 
    recommendation systems, and autonomous vehicles.
    """
    
    # Save as a test file
    with open("test_document.txt", "w") as f:
        f.write(test_content)
    
    print("1. Testing file upload...")
    
    # Step 2: Upload the document
    with open("test_document.txt", "rb") as file:
        files = {"file": ("test_document.txt", file, "text/plain")}
        upload_response = requests.post(f"{BASE_URL}/upload", files=files)
    
    if upload_response.status_code == 200:
        upload_result = upload_response.json()
        session_id = upload_result["session_id"]
        print(f"✅ File uploaded successfully. Session ID: {session_id}")
        print(f"   Extracted length: {upload_result.get('extracted_length', 'unknown')} characters")
    else:
        print(f"❌ Upload failed: {upload_response.text}")
        return
    
    print("\n2. Testing document analysis...")
    
    # Step 3: Ask about the document using the same session
    analysis_data = {
        "text": "What is this document about? Summarize the key points.",
        "operation": "analyze",
        "session_id": session_id
    }
    
    analysis_response = requests.post(f"{BASE_URL}/process", json=analysis_data)
    
    if analysis_response.status_code == 200:
        result = analysis_response.json()
        print("✅ Analysis completed!")
        print(f"Session ID: {result['session_id']}")
        print(f"\nSteps taken:")
        for step in result['steps']:
            print(f"  - {step}")
        print(f"\nResult:\n{result['processed_result']}")
    else:
        print(f"❌ Analysis failed: {analysis_response.text}")
    
    # Cleanup
    os.remove("test_document.txt")

def test_url_scraping():
    """Test URL scraping functionality"""
    
    print("\n3. Testing URL scraping...")
    
    # Test with a simple URL
    url_data = {
        "text": "What is on this webpage?",
        "operation": "analyze",
        "urls": ["https://httpbin.org/html"]  # Simple test HTML page
    }
    
    response = requests.post(f"{BASE_URL}/process", json=url_data)
    
    if response.status_code == 200:
        result = response.json()
        print("✅ URL scraping completed!")
        print(f"Scraped URLs: {len(result['scraped_urls'])}")
        for url_result in result['scraped_urls']:
            status = url_result['status']
            url = url_result['url']
            print(f"  - {url}: {status}")
            if url_result.get('content'):
                content_preview = url_result['content'][:200] + "..." if len(url_result['content']) > 200 else url_result['content']
                print(f"    Content preview: {content_preview}")
        
        print(f"\nFinal Result:\n{result['processed_result']}")
    else:
        print(f"❌ URL scraping failed: {response.text}")

def test_direct_document():
    """Test sending document content directly"""
    
    print("\n4. Testing direct document content...")
    
    document_content = """
    # Python Programming Guide
    
    Python is a high-level, interpreted programming language known for its simplicity and readability.
    
    ## Key Features:
    - Easy to learn and use
    - Cross-platform compatibility
    - Extensive standard library
    - Large ecosystem of third-party packages
    
    ## Common Use Cases:
    - Web development (Django, Flask)
    - Data science (pandas, numpy, scikit-learn)
    - Machine learning (TensorFlow, PyTorch)
    - Automation and scripting
    """
    
    data = {
        "text": "What programming language is this document about and what are its main features?",
        "operation": "analyze",
        "document_content": document_content
    }
    
    response = requests.post(f"{BASE_URL}/process", json=data)
    
    if response.status_code == 200:
        result = response.json()
        print("✅ Direct document analysis completed!")
        print(f"\nResult:\n{result['processed_result']}")
    else:
        print(f"❌ Direct document analysis failed: {response.text}")

def test_conversation_history():
    """Test getting conversation history"""
    
    print("\n5. Testing conversation history...")
    
    # First, create some conversation
    data = {
        "text": "Hello, this is a test message",
        "operation": "chat"
    }
    
    response = requests.post(f"{BASE_URL}/process", json=data)
    
    if response.status_code == 200:
        result = response.json()
        session_id = result['session_id']
        
        # Now get the conversation history
        history_response = requests.get(f"{BASE_URL}/conversation/{session_id}")
        
        if history_response.status_code == 200:
            history = history_response.json()
            print(f"✅ Retrieved conversation history for session {session_id}")
            print(f"Total messages: {history['total_messages']}")
            for i, msg in enumerate(history['messages']):
                print(f"  {i+1}. [{msg['role']}] {msg['content'][:100]}...")
        else:
            print(f"❌ Failed to get conversation history: {history_response.text}")
    else:
        print(f"❌ Failed to create conversation: {response.text}")

def check_health():
    """Check API health"""
    response = requests.get(f"{BASE_URL}/health")
    if response.status_code == 200:
        health = response.json()
        print("API Health Status:")
        print(f"  Status: {health['status']}")
        print(f"  Active Sessions: {health['active_sessions']}")
        print(f"  Google API Configured: {health['google_api_configured']}")
        return True
    else:
        print(f"❌ API health check failed: {response.text}")
        return False

def main():
    """Run all tests"""
    print("🚀 Testing Enhanced Dev Agent API")
    print("=" * 50)
    
    # Check if API is running
    if not check_health():
        print("\n❌ API is not accessible. Make sure the server is running on http://localhost:8000")
        return
    
    print("\n" + "=" * 50)
    
    # Run tests
    test_upload_and_analyze()
    test_url_scraping()
    test_direct_document()
    test_conversation_history()
    
    print("\n" + "=" * 50)
    print("🎉 All tests completed!")

if __name__ == "__main__":
    main()