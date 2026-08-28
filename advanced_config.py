"""Advanced configuration and utilities for Shopify AI Product Generator"""

import json
from typing import Dict, List, Any
from dataclasses import dataclass, asdict


@dataclass
class AIPromptConfig:
    """AI 프롬프트 커스터마이징 설정"""
    description_style: str = "professional"  # professional, casual, luxury
    seo_focus: str = "balanced"  # balanced, keywords, long-tail
    tag_count: int = 8
    description_length: str = "short"  # short (1-2줄), medium (2-3줄), long (3-4줄)
    language: str = "ko"  # ko, en
    brand_voice: str = ""  # 선택사항: 브랜드 톤 설명


@dataclass
class ShopifyConfig:
    """Shopify 설정"""
    store_url: str
    access_token: str
    api_version: str = "2024-01"
    rate_limit_enabled: bool = True
    rate_limit_per_second: int = 2


@dataclass
class GenerationConfig:
    """생성 설정"""
    generate_description: bool = True
    generate_tags: bool = True
    generate_seo: bool = True
    skip_if_existing: bool = True
    auto_update_shopify: bool = False
    batch_size: int = 10
    dry_run: bool = False  # True면 실제 업데이트 하지 않음


class ConfigManager:
    """설정 파일 관리"""

    @staticmethod
    def save_config(config: Dict[str, Any], filename: str = "config.json"):
        """설정을 JSON 파일에 저장"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        print(f"✓ 설정 저장됨: {filename}")

    @staticmethod
    def load_config(filename: str = "config.json") -> Dict[str, Any]:
        """JSON 파일에서 설정 로드"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"⚠️ 설정 파일 없음: {filename}")
            return {}

    @staticmethod
    def create_default_config() -> Dict[str, Any]:
        """기본 설정 생성"""
        return {
            "ai_prompt": asdict(AIPromptConfig()),
            "shopify": {
                "store_url": "your-store.myshopify.com",
                "access_token": "your_token_here",
                "api_version": "2024-01",
                "rate_limit_enabled": True,
                "rate_limit_per_second": 2
            },
            "generation": asdict(GenerationConfig())
        }


class PromptTemplates:
    """AI 프롬프트 템플릿"""

    DESCRIPTION_TEMPLATES = {
        "professional": """다음 상품 정보를 바탕으로 전문적이고 신뢰감 있는 상품 설명을 작성하세요.
상품명: {title}
카테고리: {category}
기존 정보: {existing}

2-3줄의 전문적인 상품 설명:""",

        "casual": """다음 상품에 대해 친근하고 재미있는 상품 설명을 작성하세요.
상품명: {title}
카테고리: {category}

2-3줄의 재미있는 설명:""",

        "luxury": """다음 고급 상품의 프리미엄 느낌을 살린 상품 설명을 작성하세요.
상품명: {title}
카테고리: {category}

2-3줄의 럭셔리한 설명:"""
    }

    SEO_TEMPLATES = {
        "balanced": """다음 상품을 위한 SEO 최적화된 메타데이터를 생성하세요.
상품명: {title}
카테고리: {category}

제약사항:
- 메타 제목 (최대 60글자): 상품명 + 주요 특징
- 메타 설명 (최대 160글자): 핵심 특징 + 행동 유도""",

        "keywords": """검색 엔진 최적화를 위해 메인 키워드를 포함한 메타데이터를 생성하세요.
상품명: {title}
카테고리: {category}

메타 제목과 설명에 검색 키워드를 포함시키세요.""",

        "long_tail": """롱테일 키워드를 포함한 메타데이터를 생성하세요.
상품명: {title}
카테고리: {category}

메타 제목과 설명에 구체적이고 길이가 긴 검색 구문을 포함시키세요."""
    }

    @staticmethod
    def get_description_prompt(product: Dict[str, Any], style: str = "professional") -> str:
        """스타일에 맞는 설명 프롬프트 생성"""
        template = PromptTemplates.DESCRIPTION_TEMPLATES.get(style, PromptTemplates.DESCRIPTION_TEMPLATES["professional"])
        return template.format(
            title=product.get('title', ''),
            category=product.get('product_type', ''),
            existing=product.get('description', '')[:200]
        )

    @staticmethod
    def get_seo_prompt(product: Dict[str, Any], focus: str = "balanced") -> str:
        """SEO 포커스에 맞는 프롬프트 생성"""
        template = PromptTemplates.SEO_TEMPLATES.get(focus, PromptTemplates.SEO_TEMPLATES["balanced"])
        return template.format(
            title=product.get('title', ''),
            category=product.get('product_type', '')
        )


class BatchProcessor:
    """배치 처리 유틸리티"""

    def __init__(self, config: GenerationConfig):
        self.config = config
        self.processed = 0
        self.failed = 0
        self.skipped = 0

    def should_generate(self, product: Dict[str, Any], field: str) -> bool:
        """필드를 생성해야 하는지 판단"""
        if not self.config.skip_if_existing:
            return True

        if field == "description":
            return not product.get('body_html') or len(str(product.get('body_html', ''))) < 20
        elif field == "tags":
            return not product.get('tags')
        elif field == "seo":
            return True  # Always generate SEO

        return True

    def get_stats(self) -> Dict[str, int]:
        """처리 통계 반환"""
        return {
            "processed": self.processed,
            "failed": self.failed,
            "skipped": self.skipped,
            "total": self.processed + self.failed + self.skipped
        }

    def log_stats(self):
        """통계 출력"""
        stats = self.get_stats()
        print("\n📊 처리 통계:")
        print(f"  처리됨: {stats['processed']}")
        print(f"  실패: {stats['failed']}")
        print(f"  스킵: {stats['skipped']}")
        print(f"  총합: {stats['total']}")


class ProductFilter:
    """제품 필터링 유틸리티"""

    @staticmethod
    def by_category(products: List[Dict[str, Any]], category: str) -> List[Dict[str, Any]]:
        """카테고리별 필터"""
        return [p for p in products if p.get('product_type', '').lower() == category.lower()]

    @staticmethod
    def by_status(products: List[Dict[str, Any]], status: str = "active") -> List[Dict[str, Any]]:
        """상태별 필터"""
        return [p for p in products if p.get('status', 'active') == status]

    @staticmethod
    def missing_description(products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """설명이 없는 제품"""
        return [p for p in products if not p.get('body_html') or len(str(p.get('body_html', ''))) < 20]

    @staticmethod
    def missing_tags(products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """태그가 없는 제품"""
        return [p for p in products if not p.get('tags')]

    @staticmethod
    def missing_either(products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """설명이나 태그가 없는 제품"""
        return [p for p in products
                if not p.get('body_html') or not p.get('tags')
                or len(str(p.get('body_html', ''))) < 20]

    @staticmethod
    def by_price_range(products: List[Dict[str, Any]], min_price: float, max_price: float) -> List[Dict[str, Any]]:
        """가격대별 필터"""
        filtered = []
        for p in products:
            for variant in p.get('variants', []):
                price = float(variant.get('price', 0))
                if min_price <= price <= max_price:
                    filtered.append(p)
                    break
        return filtered

    @staticmethod
    def by_image_count(products: List[Dict[str, Any]], min_images: int = 1) -> List[Dict[str, Any]]:
        """이미지 개수별 필터"""
        return [p for p in products if len(p.get('images', [])) >= min_images]


class FieldValidator:
    """필드 유효성 검사"""

    @staticmethod
    def validate_description(description: str, min_length: int = 20) -> tuple[bool, str]:
        """설명 유효성 검사"""
        if not description or len(description) < min_length:
            return False, f"최소 {min_length}자 이상이어야 합니다."
        if len(description) > 10000:
            return False, "최대 10000자 이하여야 합니다."
        return True, "OK"

    @staticmethod
    def validate_tags(tags: str) -> tuple[bool, str]:
        """태그 유효성 검사"""
        if not tags:
            return False, "태그가 비어있습니다."
        tag_list = [t.strip() for t in tags.split(',')]
        if len(tag_list) < 3:
            return False, "최소 3개 이상의 태그가 필요합니다."
        if len(tag_list) > 20:
            return False, "최대 20개 이하의 태그만 가능합니다."
        return True, "OK"

    @staticmethod
    def validate_seo_title(title: str) -> tuple[bool, str]:
        """SEO 타이틀 유효성 검사"""
        if not title or len(title) < 10:
            return False, "최소 10자 이상이어야 합니다."
        if len(title) > 60:
            return False, f"최대 60자입니다. 현재: {len(title)}자"
        return True, "OK"

    @staticmethod
    def validate_seo_description(description: str) -> tuple[bool, str]:
        """SEO 설명 유효성 검사"""
        if not description or len(description) < 20:
            return False, "최소 20자 이상이어야 합니다."
        if len(description) > 160:
            return False, f"최대 160자입니다. 현재: {len(description)}자"
        return True, "OK"


# 설정 저장/로드 예제
if __name__ == "__main__":
    # 기본 설정 생성
    config = ConfigManager.create_default_config()
    print("생성된 설정:")
    print(json.dumps(config, ensure_ascii=False, indent=2))

    # 설정 저장
    ConfigManager.save_config(config, "config.json")

    # 설정 로드
    loaded_config = ConfigManager.load_config("config.json")
    print("\n로드된 설정:")
    print(json.dumps(loaded_config, ensure_ascii=False, indent=2))