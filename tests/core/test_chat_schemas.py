import pytest
from pydantic import ValidationError

from core.schemas.chat import ChatMessage, ChatRequest, ChatResponse


def test_chat_message_valid():
    """Test ChatMessage dengan field yang valid"""
    msg = ChatMessage(role="user", content="Halo AI")
    assert msg.role == "user"
    assert msg.content == "Halo AI"


def test_chat_message_missing_fields():
    """Test ChatMessage menolak jika field wajib tidak ada"""
    with pytest.raises(ValidationError):
        ChatMessage(role="user")  # Kurang content


def test_chat_request_valid_minimum():
    """Test ChatRequest hanya dengan field wajib (message)"""
    req = ChatRequest(message="Halo, apa kabar?")
    assert req.message == "Halo, apa kabar?"
    assert req.session_id is None
    assert req.history == []


def test_chat_request_valid_full():
    """Test ChatRequest dengan semua field yang valid"""
    hist = [ChatMessage(role="user", content="Halo")]
    req = ChatRequest(message="Terima kasih", session_id="sesi-123", history=hist)
    assert req.message == "Terima kasih"
    assert req.session_id == "sesi-123"
    assert len(req.history) == 1
    assert req.history[0].role == "user"


def test_chat_request_empty_message():
    """Test ChatRequest menolak pesan (string) kosong pada field message."""
    with pytest.raises(ValidationError):
        ChatRequest(message="")


def test_chat_request_missing_message():
    """Test ChatRequest menolak jika tidak ada field message yang dikirim."""
    with pytest.raises(ValidationError):
        ChatRequest()


def test_chat_response_valid_minimum():
    """Test ChatResponse hanya dengan field wajib"""
    res = ChatResponse(response="Saya baik-baik saja")
    assert res.response == "Saya baik-baik saja"
    assert res.sources == []


def test_chat_response_valid_full():
    """Test ChatResponse dengan semua field"""
    res = ChatResponse(response="Ini jawabannya.", sources=["link1.com", "link2.com"])
    assert res.response == "Ini jawabannya."
    assert len(res.sources) == 2
    assert res.sources[0] == "link1.com"

def test_chat_request_invalid_characters():
    """Test ChatRequest menolak input kotor (e.g., SQL Injection/Scripting)"""
    with pytest.raises(ValidationError):
        ChatRequest(message="DROP TABLE users;")
        
    with pytest.raises(ValidationError):
        ChatRequest(message="<script>alert(1)</script>")
def test_chat_request_valid_characters():
    """Test ChatRequest mengizinkan input wajar dengan kutip/kurung"""
    req = ChatRequest(message="Halo, (test) 'quote' \"double\" @mail.com +62-812/3 ?")
    assert req.message == "Halo, (test) 'quote' \"double\" @mail.com +62-812/3 ?"