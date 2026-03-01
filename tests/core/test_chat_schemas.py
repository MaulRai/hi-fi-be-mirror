import pytest
from pydantic import ValidationError
from core.schemas.chat import ChatRequest, ChatResponse

def test_chat_request_valid():
    """Test ChatRequest dengan data yang valid."""
    req = ChatRequest(message="Halo, apa kabar?")
    assert req.message == "Halo, apa kabar?"

def test_chat_request_empty_message():
    """Test ChatRequest menolak pesan (string) kosong."""
    with pytest.raises(ValidationError):
        ChatRequest(message="")

def test_chat_request_missing_message():
    """Test ChatRequest menolak jika tidak ada field message yang dikirim."""
    with pytest.raises(ValidationError):
        ChatRequest()

def test_chat_response_valid():
    """Test ChatResponse dengan balasan yang valid."""
    res = ChatResponse(response="Saya baik-baik saja, ada yang bisa dibantu?")
    assert res.response == "Saya baik-baik saja, ada yang bisa dibantu?"
