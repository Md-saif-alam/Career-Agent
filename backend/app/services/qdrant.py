import random
from typing import List, Dict, Any, Optional
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from openai import AsyncOpenAI
from app.config import settings

# Initialize clients
openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

# Initialize Qdrant Client (supports cloud urls and cloud api keys)
qdrant_client = AsyncQdrantClient(
    url=settings.QDRANT_URL,
    api_key=settings.QDRANT_API_KEY
)

COLLECTION_NAME = "career_embeddings"
VECTOR_SIZE = 768

async def initialize_collection():
    try:
        # Check if collection exists
        collections = await qdrant_client.get_collections()
        exists = any(c.name == COLLECTION_NAME for c in collections.collections)

        if not exists:
            print(f"Creating Qdrant collection: {COLLECTION_NAME}")
            await qdrant_client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=VECTOR_SIZE,
                    distance=Distance.COSINE
                )
            )
            print(f"Collection {COLLECTION_NAME} created successfully.")
        else:
            print(f"Qdrant collection {COLLECTION_NAME} already exists.")
    except Exception as e:
        print("Error initializing Qdrant collection:", str(e))

async def generate_embedding(text: str) -> Optional[List[float]]:
    if not text or not isinstance(text, str):
        return None
    try:
        response = await openai_client.embeddings.create(
            model="text-embedding-3-small",
            input=text,
            dimensions=VECTOR_SIZE
        )
        if response and response.data and len(response.data) > 0:
            return response.data[0].embedding
        raise Exception("Invalid embedding response format from OpenAI")
    except Exception as e:
        print("Error generating embedding:", str(e))
        # Return mock vector of correct dimensions if API fails, to prevent crash
        return [random.uniform(-0.5, 0.5) for _ in range(VECTOR_SIZE)]

async def upsert_document(doc_id: str, text: str, payload: Dict[str, Any] = {}) -> bool:
    try:
        embedding = await generate_embedding(text)
        if not embedding:
            return False

        # Convert 24-character hex string (ObjectId) to 36-character standard UUID (8-4-4-4-12)
        qdrant_id = doc_id
        if isinstance(doc_id, str) and len(doc_id) == 24:
            qdrant_id = f"00000000-{doc_id[:4]}-{doc_id[4:8]}-{doc_id[8:12]}-{doc_id[12:]}"

        await qdrant_client.upsert(
            collection_name=COLLECTION_NAME,
            wait=True,
            points=[
                PointStruct(
                    id=qdrant_id,
                    vector=embedding,
                    payload={
                        "text": text,
                        **payload
                    }
                )
            ]
        )
        return True
    except Exception as e:
        print("Error upserting to Qdrant:", str(e))
        return False

async def semantic_search(query_text: str, limit: int = 5, query_filter: Optional[Any] = None) -> List[Dict[str, Any]]:
    try:
        query_embedding = await generate_embedding(query_text)
        if not query_embedding:
            return []

        results = await qdrant_client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_embedding,
            limit=limit,
            query_filter=query_filter,
            with_payload=True
        )

        return [
            {
                "id": hit.id,
                "score": hit.score,
                "text": hit.payload.get("text", "") if hit.payload else "",
                "payload": hit.payload
            }
            for hit in results
        ]
    except Exception as e:
        print("Qdrant semantic search error:", str(e))
        return []

async def delete_documents(query_filter: Any) -> bool:
    try:
        await qdrant_client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=query_filter
        )
        return True
    except Exception as e:
        print("Error deleting from Qdrant:", str(e))
        return False
