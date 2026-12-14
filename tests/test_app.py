def test_home_page_loads(client):
    response = client.get("/", follow_redirects=True)
    assert response.status_code == 200
