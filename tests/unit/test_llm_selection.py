from image_agent.catalog import ModelCatalog, chat_models, resolve_chat_model


def test_chat_models_returns_only_downloaded_chat_capable_models():
    catalog = ModelCatalog.from_api_payload({"data": [
        {"id": "Bonsai-4B", "labels": ["chat"], "downloaded": True},
        {"id": "Bonsai-image", "labels": ["image"], "downloaded": True},
        {"id": "Bonsai-pending", "labels": ["chat"], "downloaded": False},
    ]})

    assert [model.id for model in chat_models(catalog)] == ["Bonsai-4B"]


def test_resolves_unique_case_insensitive_model_id_prefix():
    catalog = ModelCatalog.from_api_payload({"data": [
        {"id": "Bonsai-4B-gguf", "labels": ["chat"], "downloaded": True},
        {"id": "SDXL-Turbo", "labels": ["image"], "downloaded": True},
    ]})

    assert resolve_chat_model(catalog, "bonsai") == "Bonsai-4B-gguf"


def test_resolves_exact_id_case_insensitively_before_prefix_matches():
    catalog = ModelCatalog.from_api_payload({"data": [
        {"id": "Bonsai", "labels": ["chat"], "downloaded": True},
        {"id": "Bonsai-4B-gguf", "labels": ["chat"], "downloaded": True},
    ]})

    assert resolve_chat_model(catalog, "BONSAI") == "Bonsai"


def test_rejects_ambiguous_prefix_and_lists_matching_models():
    catalog = ModelCatalog.from_api_payload({"data": [
        {"id": "Bonsai-4B", "labels": ["chat"], "downloaded": True},
        {"id": "Bonsai-8B", "labels": ["chat"], "downloaded": True},
    ]})

    try:
        resolve_chat_model(catalog, "bonsai")
    except ValueError as exc:
        assert "Bonsai-4B" in str(exc)
        assert "Bonsai-8B" in str(exc)
    else:
        raise AssertionError("ambiguous model name must be rejected")


def test_rejects_models_without_chat_capability_or_not_downloaded():
    catalog = ModelCatalog.from_api_payload({"data": [
        {"id": "Bonsai-image", "labels": ["image"], "downloaded": True},
        {"id": "Bonsai-chat", "labels": ["chat"], "downloaded": False},
    ]})

    try:
        resolve_chat_model(catalog, "Bonsai")
    except ValueError as exc:
        assert "chat" in str(exc).lower()
    else:
        raise AssertionError("unavailable chat model must be rejected")
