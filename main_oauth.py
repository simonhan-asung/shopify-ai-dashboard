#!/usr/bin/env python3
"""Shopify Product AI Generator CLI Tool - OAuth Version"""

import click
import os
import json
from dotenv import load_dotenv
from shopify_oauth import ShopifyOAuthSetup, ShopifyOAuthClient
from shopify_utils import ShopifyClient
from openai_utils import AIProductGenerator
from tabulate import tabulate

load_dotenv()


class Config:
    """Configuration holder"""
    def __init__(self):
        self.shopify_url = os.getenv("SHOPIFY_STORE_URL")
        self.access_token = os.getenv("SHOPIFY_ACCESS_TOKEN")
        self.client_id = os.getenv("SHOPIFY_CLIENT_ID")
        self.client_secret = os.getenv("SHOPIFY_CLIENT_SECRET")
        self.openai_key = os.getenv("OPENAI_API_KEY")
        self.client = None
        self.ai_gen = None
        self.auth_method = None  # "token" 또는 "oauth"

    def validate(self):
        """Validate required environment variables"""
        # Access Token 방식
        if self.access_token and self.shopify_url:
            self.auth_method = "token"
            self.client = ShopifyClient(self.shopify_url, self.access_token)
        # OAuth 방식
        elif self.client_id and self.client_secret and self.shopify_url and self.access_token:
            self.auth_method = "oauth"
            self.client = ShopifyOAuthClient(self.shopify_url, self.access_token)
        else:
            raise click.ClickException(
                "필요한 환경 변수가 없습니다:\n"
                "📌 Option 1: Access Token 방식\n"
                "  - SHOPIFY_STORE_URL\n"
                "  - SHOPIFY_ACCESS_TOKEN\n\n"
                "📌 Option 2: OAuth 방식 (권장)\n"
                "  - SHOPIFY_STORE_URL\n"
                "  - SHOPIFY_CLIENT_ID\n"
                "  - SHOPIFY_CLIENT_SECRET\n"
                "  - SHOPIFY_ACCESS_TOKEN (OAuth로 획득)\n\n"
                "  - OPENAI_API_KEY\n\n"
                "설정하려면: python main_oauth.py oauth-setup"
            )

        if not self.openai_key:
            raise click.ClickException("OPENAI_API_KEY가 필요합니다.")

        self.ai_gen = AIProductGenerator(self.openai_key)


config = Config()


@click.group()
def cli():
    """Shopify Product AI Generator - OAuth Version"""
    pass


@cli.command()
def oauth_setup():
    """🔐 Shopify OAuth 설정 (대화형)"""
    click.echo("\n🔐 Shopify OAuth 인증 설정\n")
    click.echo("Shopify 관리자 패널에서 정보를 준비해주세요.\n")

    # 1. 클라이언트 정보 입력
    client_id = click.prompt("Client ID", type=str)
    client_secret = click.prompt("Client Secret", type=str, hide_input=True)
    shop_url = click.prompt("스토어 URL", type=str, default="my-store.myshopify.com")
    redirect_uri = click.prompt(
        "Redirect URI",
        type=str,
        default="http://localhost:8000/callback"
    )

    # 2. OAuth 객체 생성
    from shopify_oauth import ShopifyOAuth
    oauth = ShopifyOAuth(client_id, client_secret, redirect_uri)

    # 3. 인증 URL 생성
    auth_url = oauth.get_authorization_url(shop_url)

    click.echo("\n" + "="*80)
    click.echo("📱 다음 URL을 브라우저에서 열어주세요:")
    click.echo("="*80)
    click.echo(f"\n{auth_url}\n")
    click.echo("="*80)
    click.echo("ℹ️  Shopify에서 '설치'를 클릭하면 리다이렉트됩니다.")
    click.echo("ℹ️  리다이렉트된 URL에서 'code=' 파라미터 값을 복사하세요.\n")
    click.echo("예: https://localhost:8000/callback?code=XXXXX&hmac=XXXXX\n")

    authorization_code = click.prompt("Authorization Code 입력", type=str)

    if authorization_code:
        try:
            click.echo("\n🔄 Access Token 획득 중...\n")
            token_data = oauth.get_access_token(shop_url, authorization_code)

            access_token = token_data.get('access_token')

            click.echo("✅ 성공!\n")

            # 3. .env 파일에 저장
            env_content = f"""SHOPIFY_STORE_URL={shop_url}
SHOPIFY_CLIENT_ID={client_id}
SHOPIFY_CLIENT_SECRET={client_secret}
SHOPIFY_ACCESS_TOKEN={access_token}
OPENAI_API_KEY=your_openai_api_key_here
"""

            with open('.env', 'w') as f:
                f.write(env_content)

            click.echo("✓ 설정이 .env 파일에 저장되었습니다.")
            click.echo(f"\n📋 Access Token 정보:")
            click.echo(f"  Token: {access_token[:20]}...")
            click.echo(f"  Scope: {token_data.get('scope')}")
            click.echo(f"\n⚠️  OpenAI API 키를 .env 파일에 추가해주세요!\n")

        except Exception as e:
            click.echo(f"❌ 오류: {str(e)}", err=True)
    else:
        click.echo("❌ Authorization Code가 필요합니다.")


@cli.command()
@click.option('--limit', default=10, help='Number of products to display')
def list_products(limit):
    """📦 스토어의 모든 제품 목록 조회"""
    config.validate()
    click.echo("📦 제품 목록 조회 중...\n")

    products = config.client.get_all_products(limit=min(limit, 250))

    if not products:
        click.echo("제품을 찾을 수 없습니다.")
        return

    # 테이블 데이터 준비
    table_data = []
    for product in products[:limit]:
        missing_fields = []
        if not product.get('body_html') or len(str(product.get('body_html', ''))) < 20:
            missing_fields.append('설명')
        if not product.get('tags'):
            missing_fields.append('태그')

        table_data.append([
            product.get('id'),
            product.get('title', '')[:35],
            len(product.get('images', [])),
            len(product.get('variants', [])),
            ', '.join(missing_fields) if missing_fields else '✓'
        ])

    headers = ['ID', '상품명', '📸', '변형', '빈 칸']
    click.echo(tabulate(table_data, headers=headers, tablefmt='grid'))
    click.echo(f"\n✓ 총 {len(products[:limit])}개 상품 표시")


@cli.command()
@click.argument('product_id', type=int)
def view_product(product_id):
    """👁️  제품 상세 정보 조회"""
    config.validate()
    click.echo(f"\n📋 제품 {product_id} 상세정보 조회 중...\n")

    product = config.client.get_product_by_id(product_id)

    # 기본 정보
    click.echo(f"{'='*80}")
    click.echo(f"제품명: {product.get('title', 'N/A')}")
    click.echo(f"제품 ID: {product.get('id')}")
    click.echo(f"상태: {product.get('status', 'active')}")
    click.echo(f"{'='*80}\n")

    # 설명
    click.echo(f"📝 설명:")
    click.echo(f"{product.get('body_html', 'N/A')[:200]}...\n")

    # 태그
    click.echo(f"🏷️  태그:")
    click.echo(f"{product.get('tags', '없음')}\n")

    # 이미지
    click.echo(f"📸 이미지 ({len(product.get('images', []))}개):")
    for idx, img in enumerate(product.get('images', [])[:3], 1):
        click.echo(f"  {idx}. {img.get('src', 'N/A')}\n")

    # Variants
    click.echo(f"📦 Variants ({len(product.get('variants', []))}개):")
    for v in product.get('variants', [])[:5]:
        click.echo(
            f"  - {v.get('title', 'N/A')}: {v.get('sku', 'N/A')} (${v.get('price', 'N/A')})"
        )


@cli.command()
@click.argument('product_id', type=int)
@click.option('--auto-update', is_flag=True, help='Automatically update Shopify')
def generate_info(product_id, auto_update):
    """🤖 AI로 제품 정보 생성"""
    config.validate()
    click.echo(f"\n🤖 제품 {product_id} AI 생성 중...\n")

    product = config.client.get_product_by_id(product_id)
    summary = {
        "id": product.get("id"),
        "title": product.get("title", ""),
        "description": product.get("body_html", ""),
        "tags": product.get("tags", ""),
        "product_type": product.get("product_type", ""),
    }

    click.echo(f"상품명: {summary['title']}\n")

    # 생성
    with click.progressbar(length=3, label='생성 중') as bar:
        # 설명
        if not summary['description'] or len(summary['description']) < 20:
            click.echo("\n📝 설명 생성 중...")
            description = config.ai_gen.generate_description(summary)
            click.echo(f"✓ {description}\n")
            summary['description'] = description
        bar.update(1)

        # 태그
        if not summary['tags']:
            click.echo("🏷️  태그 생성 중...")
            tags = config.ai_gen.generate_tags(summary)
            click.echo(f"✓ {tags}\n")
            summary['tags'] = tags
        bar.update(1)

        # SEO
        click.echo("🔍 SEO 생성 중...")
        seo = config.ai_gen.generate_seo_metadata(summary)
        click.echo(f"✓ 메타 제목: {seo['meta_title']}")
        click.echo(f"✓ 메타 설명: {seo['meta_description']}\n")
        bar.update(1)

    # 결과 표시
    click.echo("\n" + "="*80)
    click.echo("생성된 정보 요약:")
    click.echo("="*80 + "\n")

    # 자동 저장
    if auto_update:
        click.echo("📤 Shopify에 업데이트 중...\n")
        update_data = {
            'id': product_id,
            'body_html': summary.get('description', product.get('body_html')),
            'tags': summary.get('tags', product.get('tags')),
        }
        try:
            config.client.update_product(product_id, update_data)
            click.echo("✅ Shopify 업데이트 완료!")
        except Exception as e:
            click.echo(f"❌ 업데이트 실패: {str(e)}", err=True)


@cli.command()
@click.option('--batch-size', default=5, help='Process this many products')
@click.option('--auto-update', is_flag=True, help='Automatically update Shopify')
def generate_batch(batch_size, auto_update):
    """📦 여러 제품 일괄 생성"""
    config.validate()
    click.echo(f"\n📦 {batch_size}개 제품 일괄 생성 중...\n")

    products = config.client.get_all_products(limit=250)
    products = products[:batch_size]

    for idx, product in enumerate(products, 1):
        click.echo(f"\n[{idx}/{len(products)}] {product.get('title', 'Unknown')}")

        summary = {
            "id": product.get("id"),
            "title": product.get("title", ""),
            "description": product.get("body_html", ""),
            "tags": product.get("tags", ""),
            "product_type": product.get("product_type", ""),
        }

        try:
            generated = config.ai_gen.generate_all(summary)

            if auto_update:
                update_data = {
                    'id': product.get('id'),
                    'body_html': generated.get('description', product.get('body_html')),
                    'tags': generated.get('tags', product.get('tags'))
                }
                config.client.update_product(product.get('id'), update_data)
                click.echo("  ✅ 생성 및 저장 완료")
            else:
                click.echo("  ✓ 생성 완료")

        except Exception as e:
            click.echo(f"  ❌ 오류: {str(e)}", err=True)

    click.echo(f"\n✅ 완료!")


@cli.command()
def config_info():
    """ℹ️  현재 설정 정보 확인"""
    click.echo("\n" + "="*80)
    click.echo("현재 설정 정보")
    click.echo("="*80 + "\n")

    click.echo(f"📌 Shopify Store URL: {os.getenv('SHOPIFY_STORE_URL', '❌ 미설정')}")
    click.echo(f"🔑 Access Token: {(os.getenv('SHOPIFY_ACCESS_TOKEN', '❌ 미설정')[:20] + '...')}")
    click.echo(f"🆔 Client ID: {os.getenv('SHOPIFY_CLIENT_ID', '❌ 미설정')[:15] + '...'}")
    click.echo(f"🔒 OpenAI Key: {(os.getenv('OPENAI_API_KEY', '❌ 미설정')[:15] + '...')}\n")

    if os.getenv('SHOPIFY_CLIENT_ID') and os.getenv('SHOPIFY_ACCESS_TOKEN'):
        click.echo("✅ OAuth 설정 완료!")
    elif os.getenv('SHOPIFY_ACCESS_TOKEN'):
        click.echo("✅ Access Token 설정 완료!")
    else:
        click.echo("❌ Shopify 인증이 필요합니다. 실행: python main_oauth.py oauth-setup")


if __name__ == '__main__':
    cli()