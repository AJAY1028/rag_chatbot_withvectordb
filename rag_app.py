# rag_app_sota.py
from fastapi import FastAPI, UploadFile, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uuid, os, asyncio, json
from contextlib import asynccontextmanager
import fitz
from dotenv import load_dotenv

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance

from langchain.agents import initialize_agent, Tool
from langchain_community.chat_models import ChatOpenAI
from langchain.memory import ConversationBufferMemory
from langchain.text_splitter import RecursiveCharacterTextSplitter

import google.generativeai as genai

# --- Load environment variables ---
load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

# --- Settings ---
COLLECTION_NAME = "rag_collection"
PERSISTENT_DB = "qdrant_data"  # For persistent storage
client = QdrantClient(path=PERSISTENT_DB)
embedding_cache = {}
summary_cache = {}

# --- Async embedding (Hybrid) ---
async def embed_text_async(text: str):
    """Use caching to speed up repeated embeddings"""
    if text in embedding_cache:
        return embedding_cache[text]
    loop = asyncio.get_running_loop()
    emb = await loop.run_in_executor(
        None,
        lambda: genai.embed_content(model="models/embedding-001", content=text)["embedding"]
    )
    embedding_cache[text] = emb
    return emb

# --- PDF extraction ---
async def extract_text_from_pdf(file: UploadFile):
    file_bytes = await file.read()
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    return "".join([page.get_text() for page in doc])

# --- Lifespan for collection setup ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    vector_size = len(await embed_text_async("test"))
    client.recreate_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE)
    )
    print(f"✅ Collection {COLLECTION_NAME} initialized with vector size {vector_size}")
    yield

app = FastAPI(lifespan=lifespan)

# --- Schemas ---
class QueryRequest(BaseModel):
    session_id: str
    query: str

# --- Upload Endpoint ---
@app.post("/upload")
async def upload(session_id: str = Form(...), file: UploadFile = None):
    if not file:
        return JSONResponse({"error": "No file uploaded"}, status_code=400)

    text = await extract_text_from_pdf(file) if file.filename.lower().endswith(".pdf") else (await file.read()).decode("utf-8", errors="ignore")
    
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    chunks = splitter.split_text(text)
    embeddings = await asyncio.gather(*(embed_text_async(chunk) for chunk in chunks))
    
    doc_id = str(uuid.uuid4())
    vectors = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=emb,
            payload={"session_id": session_id, "doc_id": doc_id, "text": chunk, "filename": file.filename}
        )
        for chunk, emb in zip(chunks, embeddings)
    ]
    client.upsert(COLLECTION_NAME, vectors)
    return {"status": "success", "chunks_stored": len(chunks), "doc_id": doc_id}

# --- Tools ---
def retrieve_tool(session_id: str):
    """RAG retrieval tool with session isolation"""
    def _retrieve(query: str):
        loop = asyncio.get_event_loop()
        query_vec = loop.run_until_complete(embed_text_async(query))
        results = client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_vec,
            limit=5,
            query_filter={"must":[{"key":"session_id","match":{"value":session_id}}]}
        )
        return "\n\n".join([f"[{r.payload['filename']}] {r.payload['text']}" for r in results])
    return Tool(
        name="RAG Retriever",
        func=_retrieve,
        description="Retrieve relevant chunks from PDFs for the given session."
    )

def summarize_tool():
    """Summarization with caching"""
    def _summarize(text: str):
        if text in summary_cache:
            return summary_cache[text]
        model = genai.GenerativeModel("gemini-2.0-flash-lite")
        prompt = f"Summarize the following text concisely and clearly:\n{text}"
        response = model.generate_content(prompt)
        summary = response.text if response and response.text else "No summary generated."
        summary_cache[text] = summary
        return summary
    return Tool(
        name="Summarizer",
        func=_summarize,
        description="Summarize any provided text."
    )

# --- Agentic MRKL Endpoint ---
@app.post("/agent-query")
async def agent_query(req: QueryRequest):
    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True)
    tools = [retrieve_tool(req.session_id), summarize_tool()]

    agent = initialize_agent(
        tools,
        ChatOpenAI(model_name="gpt-4", temperature=0),
        agent="conversational-react-description",
        memory=memory,
        verbose=True
    )

    response = agent.run(req.query)
    return {
        "query": req.query,
        "response": response,
        "chat_history": memory.buffer
    }
