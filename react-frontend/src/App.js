import React, { useState, useEffect, useRef } from 'react';
import anime from 'animejs';
import './App.css';

// Generate a simple session ID
const SESSION_ID = `session_${Date.now()}`;

const LoadingIndicator = () => (
  <div className="message assistant">
    <div className="message-content loading-indicator">
      <div className="dot"></div>
      <div className="dot"></div>
      <div className="dot"></div>
    </div>
  </div>
);

function App() {
  const [text, setText] = useState('');
  const [file, setFile] = useState(null);
  const [urls, setUrls] = useState('');
  const [operation, setOperation] = useState('analyze');
  const [conversation, setConversation] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [uploadStatus, setUploadStatus] = useState('');
  const [activeContextFiles, setActiveContextFiles] = useState([]); // New state for active files
  const conversationEndRef = useRef(null);

  useEffect(() => {
    // Add a welcome message to the conversation
    setConversation([
      {
        role: 'assistant',
        content: 'Hello! How can I help you today?',
      },
    ]);
  }, []);

  useEffect(() => {
    // Animate new messages
    if (conversationEndRef.current) {
      conversationEndRef.current.scrollIntoView({ behavior: 'smooth' });

      const lastMessage = conversationEndRef.current.previousSibling;
      if (lastMessage) {
        anime({
          targets: lastMessage,
          opacity: [0, 1],
          translateY: [20, 0],
          duration: 500,
          easing: 'easeOutExpo',
        });
      }
    }
  }, [conversation]);

  const handleFileChange = (event) => {
    setFile(event.target.files[0]);
    setUploadStatus('');
  };

  const handleFileUpload = async () => {
    if (!file) {
      setUploadStatus('Please select a file first!');
      return;
    }

    setUploadStatus('Uploading...');
    const formData = new FormData();
    formData.append('file', file);
    formData.append('session_id', SESSION_ID);

    try {
      const uploadResponse = await fetch('http://localhost:8000/upload', {
        method: 'POST',
        body: formData,
      });

      if (!uploadResponse.ok) {
        throw new Error('File upload failed');
      }

      const uploadResult = await uploadResponse.json();
      setUploadStatus(`File "${file.name}" uploaded successfully! Chunks stored: ${uploadResult.chunks_stored}.`);
      
      // Add the uploaded file to active context files
      setActiveContextFiles((prevFiles) => {
        if (prevFiles.find(f => f.id === uploadResult.doc_id)) {
          return prevFiles;
        }
        return [
          ...prevFiles,
          { id: uploadResult.doc_id, name: file.name } // Use unique doc_id as ID, original filename as name
        ]
      });

      setFile(null); // Clear the file input after successful upload
    } catch (err) {
      setUploadStatus(`Error: ${err.message}`);
    }
  };

  const handleRemoveFile = (fileIdToRemove) => {
    setActiveContextFiles((prevFiles) =>
      prevFiles.filter((file) => file.id !== fileIdToRemove)
    );
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!text.trim() && !urls.trim() && activeContextFiles.length === 0) {
      setError('Please enter some text, provide a URL, or have an active context file.');
      return;
    }

    setLoading(true);
    setError(null);
    setUploadStatus('');

    // Add user message to conversation
    const userMessage = { role: 'user', content: text };
    setConversation((prev) => [...prev, userMessage]);
    setText('');

    try {
      const processResponse = await fetch('http://localhost:8000/agent-query', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          session_id: SESSION_ID,
          query: text,
        }),
      });

      if (!processResponse.ok) {
        throw new Error('Processing failed');
      }

      const processResult = await processResponse.json();

      // Add assistant response to conversation
      const assistantMessage = {
        role: 'assistant',
        content: processResult.response,
      };
      setConversation((prev) => [...prev, assistantMessage]);
    } catch (err) {
      setError(err.message);
      const errorMessage = {
        role: 'assistant',
        content: `Error: ${err.message}`,
        isError: true,
      };
      setConversation((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
      setUrls('');
    }
  };

  return (
    <div className="App">
      <header className="App-header">
        <h1>Enhanced Dev Agent</h1>
      </header>
      <main>
        <div className="chat-window">
          <div className="conversation-container">
            {conversation.map((msg, index) => (
              <div key={index} className={`message ${msg.role} ${msg.isError ? 'error' : ''}`}>
                <div className="message-content">
                  <p>{msg.content}</p>
                  {msg.steps && (
                    <div className="reasoning-steps">
                      <h4>Reasoning Steps:</h4>
                      <ul>
                        {msg.steps.map((step, i) => (
                          <li key={i}>{step}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {msg.scraped_urls && msg.scraped_urls.length > 0 && (
                    <div className="scraped-urls">
                      <h4>Scraped URLs:</h4>
                      <ul>
                        {msg.scraped_urls.map((url, i) => (
                          <li key={i}>
                            <a href={url.url} target="_blank" rel="noopener noreferrer">{url.url}</a> - {url.status}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            ))}
            {loading && <LoadingIndicator />}
            <div ref={conversationEndRef} />
          </div>
          <div className="input-area">
            <div className="file-upload-area">
              <label htmlFor="file-upload" className="file-upload-label">
                {file ? file.name : 'Select a file'}
              </label>
              <input
                id="file-upload"
                type="file"
                onChange={handleFileChange}
              />
              <button onClick={handleFileUpload} className="upload-btn">Upload</button>
            </div>
            {uploadStatus && <div className="upload-status">{uploadStatus}</div>}

            {activeContextFiles.length > 0 && (
              <div className="active-files-container">
                <h4>Active Context Files:</h4>
                <div className="active-files-list">
                  {activeContextFiles.map((file) => (
                    <div key={file.id} className="active-file-tag">
                      <span>{file.name}</span>
                      <button onClick={() => handleRemoveFile(file.id)} className="remove-file-btn">
                        X
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <form onSubmit={handleSubmit} className="input-form">
              <textarea
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Enter your query..."
                rows="3"
              />
              <div className="input-row">
                <input
                  type="text"
                  value={urls}
                  onChange={(e) => setUrls(e.target.value)}
                  placeholder="Enter URLs, comma-separated"
                  className="url-input"
                />
                <select value={operation} onChange={(e) => setOperation(e.target.value)}>
                  <option value="analyze">Analyze</option>
                  <option value="summarize">Summarize</option>
                  <option value="extract">Extract</option>
                </select>
              </div>
              <button type="submit" disabled={loading}>
                Send
              </button>
              {error && <div className="error-message">{error}</div>}
            </form>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
