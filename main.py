#!/usr/bin/env python3
"""Shopify Product AI Generator CLI Tool"""

import click
import os
from dotenv import load_dotenv
from shopify_utils import ShopifyClient
from openai_utils import AIProductGenerator
from tabulate import tabulate
import json
import pandas as pd

@cli.command()
@click.argument('excel_path', type=click.Path(exists=True))
def process_excel(excel_path):
    """Excel 파일을 읽어와 대량 작업을 수행합니다."""
    click.echo(f"📊 엑셀 파일 읽는 중: {excel_path} ...\n")
    
    try:
        df = pd.read_excel(excel_path)
        click.echo(f"✅ 총 {len(df)}줄의 데이터를 발견했습니다.\n")
        
        # 엑셀 데이터 출력해보기
        click.echo("미리보기:")
        click.echo(df.head()) # 위에서 5줄만 보여주기
        
        # 실제 작업 루프 (예: 'Product ID' 컬럼이 있는 경우)
        if 'Product ID' in df.columns:
            for index, row in df.iterrows():
                product_id = row['Product ID']
                click.echo(f"\n[{index+1}/{len(df)}] Product ID: {product_id} 처리 중...")
                # TODO: 여기에 AI 작업 코드 넣기
        else:
            click.echo("❌ 에러: 엑셀 첫 줄(헤더)에 'Product ID'라는 이름의 칸이 없습니다.", err=True)

    except Exception as e:
        click.echo(f"❌ 엑셀 파일을 읽는 중 오류가 발생했습니다: {str(e)}", err=True)
# Load environment variables
load_dotenv()


class Config:
    """Configuration holder"""
    def __init__(self):
        self.shopify_url = os.getenv("SHOPIFY_STORE_URL")
        self.shopify_token = os.getenv("SHOPIFY_ACCESS_TOKEN")
        self.openai_key = os.getenv("OPENAI_API_KEY")
        self.client = None
        self.ai_gen = None

    def validate(self):
        """Validate required environment variables"""
        if not all([self.shopify_url, self.shopify_token, self.openai_key]):
            raise click.ClickException(
                "Required environment variables missing:\n"
                "  - SHOPIFY_STORE_URL\n"
                "  - SHOPIFY_ACCESS_TOKEN\n"
                "  - OPENAI_API_KEY\n\n"
                "Please set these in .env file or environment variables"
            )
        self.client = ShopifyClient(self.shopify_url, self.shopify_token)
        self.ai_gen = AIProductGenerator(self.openai_key)


config = Config()


@click.group()
def cli():
    """Shopify Product AI Generator - Manage and enhance product information with AI"""
    pass


@cli.command()
@click.option('--limit', default=10, help='Number of products to display')
def list_products(limit):
    """List all products in your store"""
    config.validate()
    click.echo("📦 Fetching products...\n")

    products = config.client.get_all_products(limit=min(limit, 250))

    if not products:
        click.echo("No products found")
        return

    # Prepare table data
    table_data = []
    for product in products[:limit]:
        missing_fields = []
        if not product.get('body_html') or len(str(product.get('body_html', ''))) < 20:
            missing_fields.append('설명')
        if not product.get('tags'):
            missing_fields.append('태그')

        table_data.append([
            product.get('id'),
            product.get('title', '')[:40],
            len(product.get('images', [])),
            len(product.get('variants', [])),
            ', '.join(missing_fields) if missing_fields else '✓'
        ])

    headers = ['ID', '상품명', '이미지', 'Variants', '빈 칸']
    click.echo(tabulate(table_data, headers=headers, tablefmt='grid'))
    click.echo(f"\n총 {len(products[:limit])}개 상품 표시")


@cli.command()
@click.argument('product_id', type=int)
def view_product(product_id):
    """View detailed product information"""
    config.validate()
    click.echo(f"📋 Fetching product {product_id}...\n")

    product = config.client.get_product_by_id(product_id)
    click.echo(config.client.format_product_info(product))


@cli.command()
@click.argument('product_id', type=int)
@click.option('--auto-update', is_flag=True, help='Automatically update Shopify with generated content')
def generate_info(product_id, auto_update):
    """Generate missing product information with AI"""
    config.validate()
    click.echo(f"🤖 Generating AI content for product {product_id}...\n")

    product = config.client.get_product_by_id(product_id)
    summary = config.client.get_product_summary(product)

    click.echo(f"상품명: {summary['title']}\n")

    # Generate information
    with click.progressbar(length=3, label='생성 중') as bar:
        # Description
        if not summary['description'] or len(summary['description']) < 20:
            click.echo("\n📝 설명 생성 중...")
            description = config.ai_gen.generate_description(summary)
            click.echo(f"생성된 설명:\n{description}\n")
            summary['description'] = description
            bar.update(1)
        else:
            click.echo("✓ 설명 이미 있음")
            bar.update(1)

        # Tags
        if not summary['tags']:
            click.echo("\n🏷️  태그 생성 중...")
            tags = config.ai_gen.generate_tags(summary)
            click.echo(f"생성된 태그:\n{tags}\n")
            summary['tags'] = tags
            bar.update(1)
        else:
            click.echo("✓ 태그 이미 있음")
            bar.update(1)

        # SEO
        click.echo("\n🔍 SEO 메타데이터 생성 중...")
        seo = config.ai_gen.generate_seo_metadata(summary)
        click.echo(f"메타 제목: {seo['meta_title']}")
        click.echo(f"메타 설명: {seo['meta_description']}\n")
        bar.update(1)

    # Display summary
    click.echo("\n" + "="*80)
    click.echo("생성된 정보 요약:")
    click.echo("="*80)
    click.echo(f"\n📝 설명:\n{summary.get('description', 'N/A')}\n")
    click.echo(f"🏷️  태그:\n{summary.get('tags', 'N/A')}\n")
    click.echo(f"🔍 SEO 정보:")
    click.echo(f"  메타 제목: {seo['meta_title']}")
    click.echo(f"  메타 설명: {seo['meta_description']}\n")

    # Update Shopify if flag set
    if auto_update:
        click.echo("📤 Shopify에 업데이트 중...\n")
        update_data = {
            'id': product_id,
            'body_html': summary.get('description', product.get('body_html')),
            'tags': summary.get('tags', product.get('tags')),
            'metafields': [
                {
                    'namespace': 'global',
                    'key': 'meta_title',
                    'value': seo['meta_title'],
                    'type': 'string'
                },
                {
                    'namespace': 'global',
                    'key': 'meta_description',
                    'value': seo['meta_description'],
                    'type': 'string'
                }
            ]
        }
        try:
            config.client.update_product(product_id, update_data)
            click.echo("✅ Shopify 업데이트 완료!")
        except Exception as e:
            click.echo(f"❌ 업데이트 실패: {str(e)}", err=True)


@cli.command()
@click.argument('product_id', type=int)
def view_variants(product_id):
    """View and manage product variants"""
    config.validate()
    click.echo(f"📦 Product {product_id} Variants:\n")

    variants = config.client.get_product_variants(product_id)

    if not variants:
        click.echo("No variants found")
        return

    # Prepare table data
    table_data = []
    for v in variants:
        table_data.append([
            v.get('id'),
            v.get('title', 'N/A'),
            v.get('sku', 'N/A'),
            f"${v.get('price', '0')}",
            v.get('inventory_quantity', '0')
        ])

    headers = ['ID', '제목', 'SKU', '가격', '재고']
    click.echo(tabulate(table_data, headers=headers, tablefmt='grid'))


@cli.command()
@click.argument('product_id', type=int)
def view_images(product_id):
    """View product images"""
    config.validate()
    click.echo(f"📸 Product {product_id} Images:\n")

    images = config.client.get_product_images(product_id)

    if not images:
        click.echo("No images found")
        return

    # Show first 3 images
    for idx, img in enumerate(images[:3], 1):
        click.echo(f"{idx}. {img.get('src', 'N/A')}")
        if img.get('alt'):
            click.echo(f"   Alt text: {img['alt']}\n")


@cli.command()
@click.option('--batch-size', default=5, help='Process this many products')
@click.option('--auto-update', is_flag=True, help='Automatically update all products')
def generate_batch(batch_size, auto_update):
    """Generate information for multiple products"""
    config.validate()
    click.echo(f"🤖 Generating AI content for up to {batch_size} products...\n")

    products = config.client.get_all_products(limit=250)
    products = products[:batch_size]

    results = {}
    for idx, product in enumerate(products, 1):
        click.echo(f"\n[{idx}/{len(products)}] {product.get('title', 'Unknown')}")

        # Check what needs to be generated
        needs_gen = []
        if not product.get('body_html') or len(str(product.get('body_html', ''))) < 20:
            needs_gen.append('description')
        if not product.get('tags'):
            needs_gen.append('tags')

        if needs_gen:
            try:
                summary = config.client.get_product_summary(product)
                generated = config.ai_gen.generate_all(summary)
                results[product.get('id')] = generated

                if auto_update:
                    update_data = {
                        'id': product.get('id'),
                        'body_html': generated.get('description', product.get('body_html')),
                        'tags': generated.get('tags', product.get('tags'))
                    }
                    config.client.update_product(product.get('id'), update_data)
                    click.echo("  ✅ Updated in Shopify")
                else:
                    click.echo("  ✓ Generated (not saved)")
            except Exception as e:
                click.echo(f"  ❌ Error: {str(e)}", err=True)
        else:
            click.echo("  ✓ All fields complete")

    # Save results
    output_file = 'generated_products.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    click.echo(f"\n✅ 결과 저장: {output_file}")


@cli.command()
def config_setup():
    """Set up environment configuration"""
    click.echo("🔧 Shopify & OpenAI API 설정\n")

    store_url = click.prompt("Shopify 스토어 URL", default=config.shopify_url or "")
    access_token = click.prompt("Shopify Access Token", hide_input=True, default=config.shopify_token or "")
    openai_key = click.prompt("OpenAI API Key", hide_input=True, default=config.openai_key or "")

    # Create .env file
    env_content = f"""SHOPIFY_STORE_URL={store_url}
SHOPIFY_ACCESS_TOKEN={access_token}
OPENAI_API_KEY={openai_key}
"""

    with open('.env', 'w') as f:
        f.write(env_content)

    click.echo("\n✅ 설정이 .env 파일에 저장되었습니다.")