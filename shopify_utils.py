"""Shopify API utilities for product management"""
import requests
from typing import List, Dict, Optional, Any
import json


class ShopifyClient:
    """Shopify API client for managing products"""

    def __init__(self, shop_url: str, access_token: str):
        """
        Initialize Shopify client

        Args:
            shop_url: Shopify store URL (e.g., 'mystore.myshopify.com')
            access_token: Shopify admin API access token
        """
        self.shop_url = shop_url
        self.access_token = access_token
        self.base_url = f"https://{shop_url}/admin/api/2024-01"
        self.headers = {
            "X-Shopify-Access-Token": access_token,
            "Content-Type": "application/json"
        }

    def get_all_products(self, limit: int = 250) -> List[Dict[str, Any]]:
        """
        Fetch all products from store

        Args:
            limit: Number of products to fetch per request (max 250)

        Returns:
            List of product dictionaries
        """
        products = []
        url = f"{self.base_url}/products.json"
        params = {"limit": limit}

        while url:
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            data = response.json()
            products.extend(data.get("products", []))

            # Handle pagination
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
        """
        Fetch specific product details

        Args:
            product_id: Shopify product ID

        Returns:
            Product dictionary with all details
        """
        url = f"{self.base_url}/products/{product_id}.json"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()["product"]

    def get_product_images(self, product_id: int) -> List[Dict[str, Any]]:
        """
        Fetch product images

        Args:
            product_id: Shopify product ID

        Returns:
            List of image dictionaries
        """
        product = self.get_product_by_id(product_id)
        return product.get("images", [])

    def get_product_variants(self, product_id: int) -> List[Dict[str, Any]]:
        """
        Fetch product variants

        Args:
            product_id: Shopify product ID

        Returns:
            List of variant dictionaries
        """
        product = self.get_product_by_id(product_id)
        return product.get("variants", [])

    def update_product(self, product_id: int, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update product information

        Args:
            product_id: Shopify product ID
            product_data: Dictionary with fields to update

        Returns:
            Updated product dictionary
        """
        url = f"{self.base_url}/products/{product_id}.json"
        payload = {"product": product_data}
        response = requests.put(url, headers=self.headers, json=payload)
        response.raise_for_status()
        return response.json()["product"]

    def format_product_info(self, product: Dict[str, Any]) -> str:
        """
        Format product information for display

        Args:
            product: Product dictionary

        Returns:
            Formatted product information string
        """
        info = f"""
{'='*80}
제품명: {product.get('title', 'N/A')}
제품 ID: {product.get('id')}
상태: {product.get('status', 'active')}
카테고리: {product.get('product_type', 'N/A')}
{'='*80}

📝 설명 (Description):
{product.get('body_html', 'N/A')}

🏷️  태그:
{', '.join(product.get('tags', ['없음']).split(',')) if product.get('tags') else '없음'}

🔍 SEO 정보:
  - 메타 제목: {product.get('metafields', [{}])[0].get('value', 'N/A') if product.get('metafields') else 'N/A'}
  - 메타 설명: {product.get('meta_description', 'N/A') or 'N/A'}

📸 이미지 ({len(product.get('images', []))}개):
"""
        for idx, image in enumerate(product.get('images', [])[:3], 1):
            info += f"  {idx}. {image.get('src', 'N/A')}\n"

        info += f"\n📦 Variants ({len(product.get('variants', []))}개):\n"
        for variant in product.get('variants', [])[:5]:
            info += f"  - {variant.get('title', 'N/A')}: {variant.get('sku', 'N/A')} (${variant.get('price', 'N/A')})\n"

        return info

    def get_product_summary(self, product: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get summary of product fields for AI processing

        Args:
            product: Product dictionary

        Returns:
            Summary dictionary with key fields
        """
        return {
            "id": product.get("id"),
            "title": product.get("title", ""),
            "description": product.get("body_html", ""),
            "tags": product.get("tags", ""),
            "product_type": product.get("product_type", ""),
            "images_count": len(product.get("images", [])),
            "variants_count": len(product.get("variants", [])),
            "images": [img.get("src") for img in product.get("images", [])[:3]],
            "variants": [
                {
                    "id": v.get("id"),
                    "title": v.get("title"),
                    "sku": v.get("sku"),
                    "price": v.get("price"),
                    "option1": v.get("option1"),
                    "option2": v.get("option2"),
                    "option3": v.get("option3"),
                }
                for v in product.get("variants", [])
            ]
        }