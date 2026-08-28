"""OpenAI API utilities for generating product information"""
import json
from typing import Dict, Any, Optional
from openai import OpenAI


class AIProductGenerator:
    """Generate product information using OpenAI"""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        """
        Initialize AI generator

        Args:
            api_key: OpenAI API key
            model: OpenAI model to use
        """
        self.client = OpenAI(api_key=api_key)
        self.model = model

    def generate_description(self, product_data: Dict[str, Any], language: str = "ko") -> str:
        """
        Generate product description using AI

        Args:
            product_data: Product information dictionary
            language: Language code (default: 'ko' for Korean)

        Returns:
            Generated product description
        """
        prompt = f"""다음 상품 정보를 바탕으로 매력적인 상품 설명을 작성하세요.
상품명 2-3줄 분량의 설명을 한국어로 작성해주세요.

상품명: {product_data.get('title', '알 수 없음')}
카테고리: {product_data.get('product_type', '알 수 없음')}
기존 설명: {product_data.get('description', '없음')[:200]}

상품 설명 (2-3줄):"""

        response = self.client.messages.create(
            model=self.model,
            max_tokens=300,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return response.content[0].text.strip()

    def generate_tags(self, product_data: Dict[str, Any]) -> str:
        """
        Generate product tags/categories using AI

        Args:
            product_data: Product information dictionary

        Returns:
            Comma-separated tags
        """
        prompt = f"""다음 상품을 분류하기 위해 적절한 태그를 5-10개 생성하세요.
쉼표로 구분하여 반환하세요.

상품명: {product_data.get('title', '알 수 없음')}
카테고리: {product_data.get('product_type', '알 수 없음')}
설명: {product_data.get('description', '없음')[:200]}

태그 (쉼표 구분):"""

        response = self.client.messages.create(
            model=self.model,
            max_tokens=150,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return response.content[0].text.strip()

    def generate_seo_metadata(self, product_data: Dict[str, Any]) -> Dict[str, str]:
        """
        Generate SEO metadata (title and description)

        Args:
            product_data: Product information dictionary

        Returns:
            Dictionary with 'meta_title' and 'meta_description'
        """
        prompt = f"""다음 상품을 위한 SEO 최적화된 메타데이터를 생성하세요.
JSON 형식으로 반환하세요: {{"meta_title": "...", "meta_description": "..."}}

상품명: {product_data.get('title', '알 수 없음')}
카테고리: {product_data.get('product_type', '알 수 없음')}
설명: {product_data.get('description', '없음')[:200]}

제약사항:
- meta_title: 최대 60글자, 상품명 포함
- meta_description: 최대 160글자, 주요 특징 포함

JSON 응답:"""

        response = self.client.messages.create(
            model=self.model,
            max_tokens=300,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )

        try:
            result_text = response.content[0].text.strip()
            # Extract JSON from response
            if "```json" in result_text:
                json_str = result_text.split("```json")[1].split("```")[0].strip()
            elif "```" in result_text:
                json_str = result_text.split("```")[1].split("```")[0].strip()
            else:
                json_str = result_text

            seo_data = json.loads(json_str)
            return {
                "meta_title": seo_data.get("meta_title", ""),
                "meta_description": seo_data.get("meta_description", "")
            }
        except (json.JSONDecodeError, IndexError):
            return {
                "meta_title": product_data.get('title', '')[:60],
                "meta_description": product_data.get('description', '')[:160]
            }

    def generate_all(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate all missing product information

        Args:
            product_data: Product information dictionary

        Returns:
            Dictionary with generated fields
        """
        results = {}

        # Generate description if missing
        if not product_data.get('description') or len(str(product_data.get('description', ''))) < 20:
            results['description'] = self.generate_description(product_data)

        # Generate tags if missing
        if not product_data.get('tags'):
            results['tags'] = self.generate_tags(product_data)

        # Generate SEO metadata
        results['seo'] = self.generate_seo_metadata(product_data)

        return results

    def batch_generate(self, products: list) -> Dict[int, Dict[str, Any]]:
        """
        Generate information for multiple products

        Args:
            products: List of product dictionaries

        Returns:
            Dictionary mapping product_id to generated information
        """
        results = {}
        for product in products:
            product_id = product.get('id')
            results[product_id] = self.generate_all(product)
            print(f"✓ Generated info for product ID: {product_id}")

        return results