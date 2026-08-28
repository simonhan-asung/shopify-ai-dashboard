"""Shopify OAuth authentication and API client"""

import requests
import json
import os
from urllib.parse import urlencode
from dotenv import load_dotenv
from typing import Dict, Any, Optional

load_dotenv()


class ShopifyOAuth:
    """Shopify OAuth 2.0 인증 처리"""

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str = "http://localhost:8000/callback"):
        """
        Shopify OAuth 클라이언트 초기화

        Args:
            client_id: Shopify App Client ID
            client_secret: Shopify App Client Secret
            redirect_uri: OAuth 콜백 URL (기본값: localhost)
        """
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.scopes = [
            "read_products",
            "write_products",
            "read_product_listings",
        ]

    def get_authorization_url(self, shop_url: str) -> str:
        """
        인증 URL 생성

        Args:
            shop_url: Shopify 스토어 URL (예: my-store.myshopify.com)

        Returns:
            사용자를 리다이렉트할 URL
        """
        params = {
            "client_id": self.client_id,
            "scope": ",".join(self.scopes),
            "redirect_uri": self.redirect_uri,
            "state": "random_state_string"  # 실제로는 random 값 사용
        }

        auth_url = f"https://{shop_url}/admin/oauth/authorize?{urlencode(params)}"
        return auth_url

    def get_access_token(self, shop_url: str, authorization_code: str) -> Dict[str, Any]:
        """
        인증 코드로 Access Token 획득

        Args:
            shop_url: Shopify 스토어 URL
            authorization_code: OAuth 콜백에서 받은 인증 코드

        Returns:
            Access Token 정보 (access_token, scope, expires_in 등)
        """
        token_url = f"https://{shop_url}/admin/oauth/access_token"

        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": authorization_code
        }

        response = requests.post(token_url, json=payload)
        response.raise_for_status()

        token_data = response.json()

        # 토큰 저장
        self.save_token(token_data)

        return token_data

    def save_token(self, token_data: Dict[str, Any], filename: str = "shopify_tokens.json"):
        """
        Access Token을 파일에 저장

        Args:
            token_data: 토큰 데이터
            filename: 저장할 파일명
        """
        with open(filename, 'w') as f:
            json.dump(token_data, f, indent=2)
        print(f"✓ 토큰 저장됨: {filename}")

    def load_token(self, filename: str = "shopify_tokens.json") -> Optional[Dict[str, Any]]:
        """
        저장된 Access Token 로드

        Args:
            filename: 토큰 파일명

        Returns:
            토큰 데이터 또는 None
        """
        try:
            with open(filename, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            return None


class ShopifyOAuthClient:
    """OAuth 방식의 Shopify API 클라이언트"""

    def __init__(self, shop_url: str, access_token: str, api_version: str = "2024-01"):
        """
        Initialize Shopify OAuth Client

        Args:
            shop_url: Shopify store URL (e.g., 'mystore.myshopify.com')
            access_token: OAuth Access Token
            api_version: API version
        """
        self.shop_url = shop_url
        self.access_token = access_token
        self.base_url = f"https://{shop_url}/admin/api/{api_version}"
        self.headers = {
            "X-Shopify-Access-Token": access_token,
            "Content-Type": "application/json"
        }

    def get_shop_info(self) -> Dict[str, Any]:
        """스토어 정보 조회"""
        url = f"{self.base_url}/shops/current.json"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()

    def get_all_products(self, limit: int = 250) -> list:
        """모든 제품 조회"""
        products = []
        url = f"{self.base_url}/products.json"
        params = {"limit": limit}

        while url:
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            data = response.json()
            products.extend(data.get("products", []))

            # 페이지네이션
            url = None
            if "Link" in response.headers:
                links = response.headers["Link"].split(",")
                for link in links:
                    if 'rel="next"' in link:
                        url = link.split(";")[0].strip("<> ")
                        params = {}
                        break

        return products

    def get_product_by_id(self, product_id: int) -> Dict[str, Any]:
        """특정 제품 조회"""
        url = f"{self.base_url}/products/{product_id}.json"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()["product"]

    def update_product(self, product_id: int, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """제품 정보 업데이트"""
        url = f"{self.base_url}/products/{product_id}.json"
        payload = {"product": product_data}
        response = requests.put(url, headers=self.headers, json=payload)
        response.raise_for_status()
        return response.json()["product"]


class ShopifyOAuthSetup:
    """Shopify OAuth 설정 도우미"""

    @staticmethod
    def setup_cli():
        """CLI에서 대화형 OAuth 설정"""
        print("\n🔐 Shopify OAuth 설정\n")

        client_id = input("Client ID: ").strip()
        client_secret = input("Client Secret: ").strip()
        shop_url = input("스토어 URL (예: my-store.myshopify.com): ").strip()
        redirect_uri = input("Redirect URI (기본값: http://localhost:8000/callback): ").strip()

        if not redirect_uri:
            redirect_uri = "http://localhost:8000/callback"

        # OAuth 객체 생성
        oauth = ShopifyOAuth(client_id, client_secret, redirect_uri)

        # 인증 URL 생성
        auth_url = oauth.get_authorization_url(shop_url)

        print("\n" + "="*80)
        print("📱 다음 URL을 브라우저에서 열어주세요:")
        print("="*80)
        print(f"\n{auth_url}\n")
        print("="*80)
        print("✓ Shopify에서 '설치'를 클릭하면 리다이렉트됩니다.")
        print("✓ 리다이렉트된 URL에서 'code=' 파라미터를 복사하세요.\n")

        authorization_code = input("Authorization Code: ").strip()

        if authorization_code:
            try:
                print("\n🔄 Access Token 획득 중...\n")
                token_data = oauth.get_access_token(shop_url, authorization_code)

                print("✅ 성공!")
                print(f"\nAccess Token: {token_data.get('access_token')[:20]}...")
                print(f"Scope: {token_data.get('scope')}")

                # .env 파일 업데이트
                env_content = f"""SHOPIFY_STORE_URL={shop_url}
SHOPIFY_ACCESS_TOKEN={token_data.get('access_token')}
SHOPIFY_CLIENT_ID={client_id}
SHOPIFY_CLIENT_SECRET={client_secret}
"""
                with open('.env', 'w') as f:
                    f.write(env_content)

                print("\n✓ 설정이 .env 파일에 저장되었습니다.")

            except requests.exceptions.RequestException as e:
                print(f"\n❌ 오류: {str(e)}")
                print("Authorization Code를 다시 확인해주세요.")
        else:
            print("❌ Authorization Code가 없습니다.")


# 사용 예제
if __name__ == "__main__":
    # 1. CLI 설정
    ShopifyOAuthSetup.setup_cli()

    # 2. 저장된 토큰으로 클라이언트 생성
    # oauth_client = ShopifyOAuthClient(
    #     shop_url=os.getenv("SHOPIFY_STORE_URL"),
    #     access_token=os.getenv("SHOPIFY_ACCESS_TOKEN")
    # )
    #
    # # 스토어 정보 조회
    # shop_info = oauth_client.get_shop_info()
    # print(json.dumps(shop_info, indent=2))