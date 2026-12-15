# Made by Seb C with LOVE, 2025-2026
import os
import re
import json
import uuid
import shutil
import argparse
import requests
import urllib.parse
from PIL import Image
from io import BytesIO
from zipfile import ZipFile
from bs4 import BeautifulSoup
from dataclasses import dataclass

"""Current Potential Problems + Notes ig:
- I'd like to convert this into a class, and also move to using tempfile when I'm truly done
- I need to add some sort of image caching, the vast majority of all of the runtime is just downloading the images
- I wanna enumerate through all the tags on the site and generate compilations for all of them, but that'll take a good while
- Since footnotes use the same [] format, they get converted into quotes when they shouldn't be
"""

POSTS_URL = "https://witchculttranslation.com/wp-json/wp/v2/posts?per_page=100"
IMAGE_FORMAT = "jpeg"
CATEGORIES = {
    "additions": 20,
    "announcements": 10,
    "arc-1": 14,
    "arc-5": 3,
    "arc-6": 4,
    "arc-7": 13,
    "arc-8": 17,
    "arc-9": 19,
    "arc-10": 24,
    "edited-machine-translation": 16,
    "low-quality-translation": 12,
    "other": 6,
    "side-stories": 15,
    "uncategorized": 1
}

@dataclass
class Resource:
    id: str
    href: str
    media_type: str
    name: str

@dataclass
class Epub:
    title: str
    identifier: str
    resources: list[Resource]

# Sets up the basic epub structure, file and object-wise
def setup_epub(title: str, cover_path: str) -> Epub:
    # Epub has begun...
    epub = Epub(title, str(uuid.uuid4()), list())
    
    # Clear any previous temp files
    if os.path.exists("temp"):
        shutil.rmtree("temp")
    os.mkdir("temp")
    
    # Copy cover
    Image.open(cover_path).convert("RGB").save("temp/cover." + IMAGE_FORMAT)
    epub.resources.append(Resource("cover", "cover." + IMAGE_FORMAT, "image/" + IMAGE_FORMAT, "cover"))
    
    # Setup directories
    os.chdir("temp")
    os.mkdir("META-INF")
    os.mkdir("OEBPS")
    os.mkdir("OEBPS/images")
    os.mkdir("OEBPS/text")
    
    # Generate necessary basic files
    open("mimetype", "w+").write("application/epub+zip")
    open("META-INF/container.xml", "w+").write('<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
    open("titlepage.xhtml", "w+").write('<?xml version=\'1.0\' encoding=\'utf-8\'?><html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en"><head><meta http-equiv="Content-Type" content="text/html; charset=UTF-8"/><meta name="calibre:cover" content="true"/><title>Cover</title><style type="text/css" title="override_css">@page {padding: 0pt; margin:0pt} body { text-align: center; padding:0pt; margin: 0pt; }</style></head><body><div><svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" width="100%" height="100%" viewBox="0 0 1241 1749" preserveAspectRatio="none"><image width="1241" height="1749" xlink:href="cover.' + IMAGE_FORMAT + '"/></svg></div></body></html>')
    open("style.css", "w+").write(".text { display: block; line-height: 1.2em; text-align: justify; margin: 0; padding: 0; text-indent: 20pt; } body { display: block; font-family: serif; font-size: 1em; padding-left: 0; padding-right: 0; margin: 0; } *:not(.text) + .text { text-indent: 0; }")
    epub.resources.append(Resource("ncx", "toc.ncx", "application/x-dtbncx+xml", "TOC.ncx"))
    epub.resources.append(Resource("css", "style.css", "text/css", "style.css"))
    
    return epub

# Adds a post to an epub
def add_post(epub: Epub, post: dict):
    # Convenience
    content: str = post["content"]["rendered"]
    filename = f"OEBPS/text/{post['slug']}.xhtml".replace("%", "_")
    
    # Correct some parts of the text
    content = content.replace("[", "“") # I'd like this part to be a bit more sophisticated, as to let footnotes be done correctly
    content = content.replace("]", "”")
    content = content.replace("&nbsp;", "&#160;")
    content = content.replace("&copy;", "&#169;")
    content = content.replace("&reg;", "&#174;")
    content = content.replace("&mdash;", "&#8212;")
    content = content.replace("&ndash;", "&#8211;")
    content = content.replace("&lsquo;", "&#8216;")
    content = content.replace("&rsquo;", "&#8217;")
    content = content.replace("&ldquo;", "&#8220;")
    content = content.replace("&rdquo;", "&#8221;")
    content = content.replace("&hellip;", "&#8230;")
    content = content.replace("&lt;", "&#60;")
    content = content.replace("&gt;", "&#62;")
    content = content.replace("&amp;", "&#38;")
    content = content.replace('<p>', '<p class="text">')
    
    # Download and save the images
    images = re.finditer(r'<img.*\ssrc="(\S*)"\s.*\/>', content)
    if images:
        if type(images) != list:
            images = list(images)
        
        for tag in images:
            # Urllllll
            url = tag.groups()[0].replace("&amp;", "&")  # Stupid typos
            img_name = os.path.splitext(os.path.basename(urllib.parse.urlparse(url).path))[0] + "." + IMAGE_FORMAT  # Fun line :)
            path = "OEBPS/images/" + img_name
            internal_path = '../../' + path
            
            # Doesn't exist, download the image, save as jpeg for goodness
            if not img_name in os.listdir("OEBPS/images/"):
                print("  Downloading " + url)
                try:
                    r = requests.get(url, headers={"User-Agent": "curl/8.13.0"})  # Curl to hopefully avoid some rate limits
                    if r.status_code != 200: print("WARNING: Image status code not 200", r)
                    Image.open(BytesIO(r.content)).convert("RGB").save(path)
                except Exception as e:
                    print("  Failed to download:", str(e))
                    continue
                
                # It's now a resource :)
                epub.resources.append(Resource(
                    img_name,
                    path,
                    "image/" + IMAGE_FORMAT,
                    "Image"
                ))
            # It already exists, convenient!
            else:
                print("  Image already exists,", url)
            
            # Do replacement after all that
            content = content.replace(tag.group(), f'<p style="text-align: center;"><img src="{internal_path}" alt="A cool image" style="max-width: 100vw; max-height: 100vh; width: auto; height: auto;"/></p>')
            
    # Do the structure
    full_html  = f'<?xml version="1.0" encoding="UTF-8"?>\n<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en" xml:lang="en">\n<head>\n<title>{post["title"]["rendered"]}</title>\n<link href="../../style.css" rel="stylesheet" type="text/css"/>\n</head>\n<body>\n'
    full_html += f'<h1 style="text-align: center;">{post["title"]["rendered"]}</h1>\n'
    full_html += content
    full_html += "</body>\n</html>"
    
    # Chuck through BeautifulSoup to fix any HTML errors (believe me they did exist)
    full_html = str(BeautifulSoup(full_html, "lxml"))
    
    # Copy over the text content
    with open(filename, "w+", encoding="utf-8") as html:
        html.write(full_html)
    
    # You're a Resource now :)
    epub.resources.append(Resource(
        post["slug"],
        filename,
        "application/xhtml+xml",
        post["title"]["rendered"]
    ))

# Writes an epub file
def save_epub(epub: Epub):
    # Convenience
    epub.resources.append(Resource("toc", "toc.xhtml", "application/xhtml+xml", "Table of Contents"))
    epub.resources.append(Resource("titlepage", "titlepage.xhtml", "application/xhtml+xml", "Title Page"))
    spine = [r for r in epub.resources if "html" in r.media_type][::-1]
    
    # Preliminary stuff, need TOC
    with open("toc.ncx", "w+", encoding="utf-8") as toc:
        toc.write("<?xml version='1.0' encoding='utf-8'?>")
        toc.write('<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="eng">\n')
        toc.write(f'<head>\n\t<meta name="dtb:uid" content="{epub.identifier}"/>\n\t<meta name="dtb:depth" content="2"/>\n\t<meta name="dtb:generator" content="Me :)"/>\n\t<meta name="dtb:totalPageCount" content="0"/>\n\t<meta name="dtb:maxPageNumber" content="0"/>\n</head>\n')
        toc.write(f'<docTitle>\n\t<text>{epub.title}</text>\n</docTitle>\n')
        toc.write('<navMap>\n')
        for i, resource in enumerate(spine):
            toc.write(f'\t<navPoint id="num_{i+1}" playOrder="{i+1}" class="chapter"><navLabel><text>{resource.name}</text></navLabel><content src="{resource.href}"/></navPoint>\n')
        toc.write('</navMap>\n</ncx>')
    
    # Need more TOC
    with open("toc.xhtml", "w+", encoding="utf-8") as toc:
        toc.write('<?xml version=\'1.0\' encoding=\'utf-8\'?>\n<html lang="en" xml:lang="en" xmlns="http://www.w3.org/1999/xhtml">\n<head>\n\t<title>Table of Contents</title>\n\t<link href="style.css" rel="stylesheet" type="text/css"/>\n</head>\n<body>\n\t<h1>Table of Contents</h1>\n')
        for resource in spine:
            toc.write(f'\t<p><a href="{resource.href}">{resource.name}</a></p>\n')
        toc.write("</body></html>")
    
    # Generate content.opf file
    with open("content.opf", "w+", encoding="utf-8") as content:
        # Metadata part, nearly as minimal as possible for epub2 (apparently)
        content.write('<?xml version="1.0"  encoding="UTF-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="uuid_id">\n<metadata xmlns:opf="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:calibre="http://calibre.kovidgoyal.net/2009/metadata">\n\t<dc:publisher>Witch Cult Translations</dc:publisher>\n')
        content.write(f'\t<dc:title>{epub.title}</dc:title>\n')
        content.write(f'\t<dc:identifier id="uuid_id" opf:scheme="uuid">{epub.identifier}</dc:identifier>\n')
        content.write('\t<dc:language>en</dc:language>\n')
        content.write('\t<dc:creator opf:role="aut" opf:file-as="Nagatsuki, Tappei">Tappei Nagatsuki</dc:creator>\n\t<meta name="cover" content="cover"/>\n</metadata>')
        
        # Manifest time
        content.write("<manifest>\n")
        for resource in epub.resources:
            content.write(f'\t<item id="{resource.id}" href="{resource.href}" media-type="{resource.media_type}"/>\n')
        content.write("</manifest>\n")
        
        # And now for the spine
        content.write('<spine toc="ncx">\n')
        for resource in spine:
            content.write(f'\t<itemref idref="{resource.id}"/>\n')
        content.write("</spine>\n")
        
        # Oh boy, guide time
        content.write("<guide>\n")
        content.write('\t<reference type="toc" href="toc.xhtml" title="Table of Contents"/>\n')
        content.write('\t<reference type="cover" href="titlepage.xhtml" title="Cover"/>\n')
        content.write("</guide>\n</package>")
    
    # Generate zip file
    with ZipFile("../" + epub.title + ".epub", "w") as out:
        out.write("mimetype")
        out.write("META-INF/container.xml")
        out.write("content.opf")
        for resource in epub.resources:
            out.write(resource.href)
    
    # Bail!
    os.chdir("..")

# Scrapes WCT's Wordpress API for the posts and returns the ones we want
def scrape_wct(categories: list[str], posts: list[str], rescrape: bool = False) -> list[dict]:
    full_posts = list()
    wanted_posts = list()
    
    if not categories: categories = list()
    if not posts: posts = list()
    
    # Scraping time!
    if rescrape or not os.path.exists("scrape.json"):
        print("Scraping WCT into JSON database...")
        page = 1
        while True:
            print("  Getting page", page)
            r = requests.get(POSTS_URL + f"&page={page}").json()
            if type(r) != list:
                print("  No more pages, done scraping!")
                break
            
            full_posts.extend(r)
            page += 1
        json.dump(full_posts, open("scrape.json", "w+"))
    else:
        print("  Full scrape already exists, using that!")
        full_posts = json.load(open("scrape.json"))
    
    # Filter by wanted
    for post in full_posts:
        # Links are easy
        if post["link"] in posts:
            wanted_posts.append(post)
            continue
        
        # Categories less so
        for cat in categories:
            cat = CATEGORIES.get(cat, -1)
            if cat in post["categories"] or cat == -1:
                wanted_posts.append(post)
                continue
    
    return wanted_posts if len(wanted_posts) > 0 else full_posts

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="wctgen",
        description="A program which downloads Re:Zero WN translations from Witch Cult Translations and generates an EPUB from them."
    )
    
    parser.add_argument("title", type=str, help="The title of the EPUB you want to generate")
    parser.add_argument("cover", type=str, help="Path to the cover you want to use")
    
    parser.add_argument("-c", "--categories", type=lambda arg: arg.split(","), help=f"Categories split by a comma (,) (Optional)  Valid categories are ({', '.join(CATEGORIES.keys())})")
    parser.add_argument("-p", "--posts", type=lambda arg: arg.split(","), help="Post/chapter URLs split by a comma (,) (Optional)")
    
    parser.add_argument("-k", "--kepub", action="store_true", help="Attempt to convert the output epub into a kepub file, assuming you have Kepubify on PATH (Optional)")
    parser.add_argument("-r", "--rescrape-json", action="store_true", help="Force re-scrape the JSON database (Optional)")
    
    return parser.parse_args()

def main() -> None:
    args = parse_args()
    print("Scraping WCT...")
    posts = scrape_wct(args.categories, args.posts, args.rescrape_json)
    epub = setup_epub(args.title, args.cover)
    
    for i, post in enumerate(posts):
        print(f"({i+1}/{len(posts)})", "Adding post", post["slug"])
        add_post(epub, post)
        
    print("Saving epub...")
    save_epub(epub)
    
    if args.kepub:
        print("Converting to kepub...")
        os.system(f'kepubify "{epub.title + ".epub"}"')
        os.rename(f"{epub.title}_converted.kepub.epub", f"{epub.title} (Generated).kepub.epub")
    
    print("All done!")

if __name__ == "__main__":
    main()
