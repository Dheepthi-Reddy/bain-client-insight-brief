def test_pdf_export_returns_a_valid_pdf(client, sample_brief_payload):
    resp = client.post("/api/export/pdf", json=sample_brief_payload)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content[:4] == b"%PDF"
    assert "attachment" in resp.headers["content-disposition"]


def test_pptx_export_returns_a_valid_deck(client, sample_brief_payload):
    resp = client.post("/api/export/pptx", json=sample_brief_payload)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    )
    assert resp.content[:2] == b"PK"  # OOXML files are zip archives


def test_docx_export_returns_a_valid_document(client, sample_brief_payload):
    resp = client.post("/api/export/docx", json=sample_brief_payload)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert resp.content[:2] == b"PK"


def test_export_filenames_use_the_company_name(client, sample_brief_payload):
    resp = client.post("/api/export/pdf", json=sample_brief_payload)
    assert "Stripe_brief.pdf" in resp.headers["content-disposition"]


def test_email_export_endpoint_does_not_exist(client, sample_brief_payload):
    """Regression test: the email export feature was removed by
    request. Make sure it doesn't quietly come back."""
    resp = client.post("/api/export/email", json=sample_brief_payload)
    assert resp.status_code == 404
