"""
Blog Router
Handles blog listing, individual blog posts, and blog management
"""
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import os

from app.database import get_db
from app.routers.auth import get_current_user_from_cookie

router = APIRouter(prefix="/blogs", tags=["blogs"])
templates = Jinja2Templates(directory="templates")


async def get_user_or_none(request: Request, db: Session = Depends(get_db)):
    """Get user from cookie or return None (for public pages)"""
    session_token = request.cookies.get("session_token")
    if not session_token:
        return None
    try:
        return await get_current_user_from_cookie(session_token=session_token, db=db)
    except:
        return None


# Blog post model (can be moved to models.py later)
class BlogPost:
    def __init__(self, slug: str, title: str, content: str, author: str, 
                 published_date: datetime, tags: List[str] = None, 
                 excerpt: str = None, featured: bool = False):
        self.slug = slug
        self.title = title
        self.content = content
        self.author = author
        self.published_date = published_date
        self.tags = tags or []
        self.excerpt = excerpt or content[:200] + "..." if len(content) > 200 else content
        self.featured = featured


# Sample blog posts (in production, this would come from a database)
SAMPLE_BLOG_POSTS = [
    BlogPost(
        slug="introducing-datakru",
        title="Introducing DataKru",
        content="""
        <h1>Introducing DataKru</h1>
        
        <p><strong>DataKru = Data + Krutrim</strong> (data and AI in Hindi).</p>
        <p>Our mission is to make powerful, practical data and AI tools accessible to everyone.</p>
        <p>We believe data should empower decision-making, not slow it down.</p>
        <p>DataKru is built to simplify complexity, shorten the path from raw data to insight, and help teams move with confidence.</p>
        <p>Bring your raw data. We help you unlock insights, create real business value, and grow with confidence — so your focus stays on building the business, not managing complexity.</p>
        
        <hr>
        
        <h2>The Problem</h2>
        <p>After 10+ years in tech, specifically in Data, I've seen a pattern that keeps repeating:</p>
        <p>Here's what I've observed: <strong>Smaller companies have bigger ambitions. Larger companies have better resources.</strong></p>
        <p>That shouldn't be how it works.</p>
        <p>After years in the industry, I've realized something fundamental: <strong>data democratization is a myth.</strong></p>
        <p>Enterprise tools cost ₹10 lakh+ (~$12,000 USD) per year. They require PhD-level expertise. They take months to implement. And they're designed by enterprises, for enterprises.</p>
        <p>Everyone else is left behind.</p>
        <p>I've spent years thinking about this problem. Why does access to data intelligence follow wealth? Why does a solo founder with a 10x better idea lose to a well-funded competitor with just slightly better insights?</p>
        <p>The answer is simple: <strong>Data tools are gatekept by enterprise budgets.</strong></p>
        
        <hr>
        
        <h2>Why This Matters</h2>
        <p>India is home to 1.4 billion people — and millions of businesses of every size.</p>
        <p>From neighborhood kirana stores to fast-growing startups, from manufacturers to global enterprises.</p>
        <p>What they all have in common today? <strong>Data.</strong></p>
        <p>What many still struggle with? <strong>Turning that data into value.</strong></p>
        <p>Across India — and across the world — businesses generate data every single day: sales records, customer interactions, operations data, supply chain data.</p>
        <p>But for most, this data remains underused.</p>
        <p>A kirana store owner could understand buying patterns and optimize inventory.</p>
        <p>A SaaS founder could spot churn early and improve retention.</p>
        <p>A logistics company could anticipate delays before customers feel them.</p>
        <p>A manufacturer could forecast demand with greater confidence.</p>
        <p>The opportunity is everywhere — not limited by geography or business size.</p>
        <p>Yet for many businesses, data still feels complex, slow, or out of reach.</p>
        <p>Not because they lack ambition or ideas — but because extracting insights often feels harder than it should.</p>
        <p>This isn't about technology gaps.</p>
        <p>It's about making intelligence simple, practical, and accessible — at any scale.</p>
        <p><strong>That's the problem DataKru is built to solve.</strong></p>
        
        <hr>
        
        <h2>The Three Walls Blocking Data Democratization</h2>
        
        <h3>Wall 1: The Cost Wall</h3>
        <p>Enterprise BI tools: ₹10-50 lakh (~$12,000-60,000 USD) per year.</p>
        <p>Data warehouses: ₹5-20 lakh (~$6,000-24,000 USD) setup + ongoing costs.</p>
        <p>Data engineering: ₹25-50 lakh (~$30,000-60,000 USD) in annual salaries.</p>
        <p>Total cost for a mid-market company? <strong>₹50-100 lakh (~$60,000-120,000 USD) per year.</strong></p>
        <p>For a startup with ₹20 lakh (~$24,000 USD) annual revenue, this is impossible.</p>
        
        <h3>Wall 2: The Complexity Wall</h3>
        <p>These tools are built for specialists.</p>
        <p>SQL queries. ETL pipelines. Data modeling. Schema design. Slowly Changing Dimensions. Star schemas.</p>
        <p>A non-technical founder shouldn't need to understand any of that just to know: <em>"Which customer segment is most profitable?"</em></p>
        <p>But today, they do.</p>
        
        <h3>Wall 3: The Speed Wall</h3>
        <p>Enterprise solutions take months to implement.</p>
        <p>Months to provision. Months to configure. Months to train teams.</p>
        <p>By the time you have insights, the business has moved on.</p>
        <p>Founders need answers in days, not months.</p>
        
        <hr>
        
        <h2>This Is Why DataKru Exists</h2>
        <p><strong>We're tearing down those three walls.</strong></p>
        <p>DataKru provides six production-ready tools that solve real data problems:</p>
        
        <h3><strong>Data Ingestion</strong></h3>
        <p>Upload and process your data files instantly. No engineering required. CSV, JSON, Parquet, database exports—just upload.</p>
        
        <h3><strong>EDA Reports</strong></h3>
        <p>Exploratory Data Analysis that would take a senior engineer weeks now takes you minutes. Understand your data instantly.</p>
        
        <h3><strong>Data Quality</strong></h3>
        <p>Automatically validate your data. Catch problems before they cost you. Missing values, duplicates, anomalies—all detected automatically.</p>
        
        <h3><strong>Transformation</strong></h3>
        <p>Transform and process data like a senior engineer would, but without writing code. Business logic without SQL.</p>
        
        <h3><strong>Data Lineage</strong></h3>
        <p>Track where your data comes from, where it goes. Understand data flow. Audit data movement. No black boxes.</p>
        
        <h3><strong>Data Visualization</strong></h3>
        <p>Interactive dashboards that tell stories. Not just charts—insights that drive decisions.</p>
        
        <p>These aren't toys. They're production tools used by companies processing terabytes of data.</p>
        <p>The difference? <strong>They're designed for humans first. Engineers second.</strong></p>
        
        <hr>
        
        <h2>What's Coming: The Intelligence Layer</h2>
        <p>Today's tools let you <strong>see</strong> your data.</p>
        <p>What you actually need is for your data to <strong>work for you.</strong></p>
        <p>That's why we're building two capabilities that will fundamentally change how people interact with data:</p>
        
        <h3><strong>Q2 2026: Data & AI Agents</strong></h3>
        <p>Stop querying. Start asking.</p>
        <p><em>"Which customer segment is most profitable?"</em> → Instant answer.</p>
        <p><em>"Show me anomalies in last week's transactions"</em> → Found and visualized.</p>
        <p><em>"What's driving churn in the mobile app?"</em> → Analysis complete.</p>
        <p>No SQL. No Python. No PhD required.</p>
        <p>Just ask. Get answers.</p>
        
        <h3><strong>Q3 2026: Voice-Based Data & AI Agent</strong></h3>
        <p>Data exploration becomes conversational.</p>
        <p><em>"Hey DataKru, how's our pipeline performing?"</em></p>
        <p><em>"What's trending with mobile users this week?"</em></p>
        <p><em>"Where are we losing customers?"</em></p>
        <p>Talk to your data like you talk to a colleague. The future isn't dashboards—it's conversation.</p>
        
        <hr>
        
        <h2>The Philosophy Behind DataKru</h2>
        <p>We're inspired by companies that changed industries through democratization and customer obsession:</p>
        <p><strong>OpenAI</strong> democratized AI research (what was locked behind academia is now accessible)</p>
        <p><strong>Stripe</strong> democratized payments (what required enterprise integrations is now 5 minutes)</p>
        <p><strong>GitHub</strong> democratized code sharing (what was locked in private repos is now collaborative)</p>
        <p><strong>Zepto</strong> showed relentless customer obsession — customers are always first</p>
        <p><strong>Apple</strong> proved simple design can be used by everyone — complexity hidden, simplicity exposed</p>
        <p>DataKru does the same for <strong>data and AI access.</strong></p>
        <p>Our philosophy is simple:</p>
        <ol>
            <li><strong>Build for everyone</strong> — From solo founder to Fortune 500, anyone should be able to use these tools</li>
            <li><strong>Simple first</strong> — Like Apple: complexity is hidden, simplicity is exposed. Design so that it can be used by everyone</li>
            <li><strong>Customer obsession</strong> — Like Zepto: customers are always first. Relentless focus on solving real problems</li>
            <li><strong>Open by default</strong> — Transparency builds trust. You should see our roadmap, our decisions, our thinking</li>
            <li><strong>Ship fast</strong> — Better to be 80% ready than never ready. We'll iterate with you</li>
            <li><strong>Build in public</strong> — You should see how we build, what we're learning, where we struggle</li>
        </ol>
        
        <hr>
        
        <h2>What Success Looks Like</h2>
        <p>By the end of 2026, we want:</p>
        <ul>
            <li><strong>Data & AI agents live</strong> (Q2) solving problems without code</li>
            <li><strong>Voice-based agents live</strong> (Q3) making data conversational</li>
            <li><strong>100 businesses making better decisions</strong> because of DataKru</li>
            <li><strong>Sustainable business model</strong> where you pay if you want (premium features, enterprise support)</li>
        </ul>
        <p>We're not chasing unicorn status. We're not trying to become a $1B company overnight.</p>
        <p>We're trying to solve a real problem for real people.</p>
        
        <hr>
        
        <h2>Why I'm Building DataKru</h2>
        <p>After 10+ years in tech, I've seen the same problem repeat itself: great ideas and ambitious founders are held back not by lack of vision, but by lack of access to data intelligence tools.</p>
        <p>I'm building DataKru because I believe <strong>data and AI should be accessible to everyone</strong>, not just enterprises with massive budgets.</p>
        <p><strong>DataKru = Data + Krutrim</strong> (Data and AI in Hindi). Our name reflects our mission: democratizing data and AI access for everyone, everywhere.</p>
        <p>When data tools aren't locked behind enterprise budgets:</p>
        <ul>
            <li>→ Startups move faster</li>
            <li>→ Small businesses compete based on insight, not capital</li>
            <li>→ Good ideas win based on execution, not funding</li>
            <li>→ Every person with ambition has a fair shot</li>
        </ul>
        <p>That's the world we're building toward. <strong>This is Day 1 of that commitment.</strong></p>
        
        <hr>
        
        <h2>If You're Reading This</h2>
        <p>You probably fall into one of these categories:</p>
        
        <h3>You're a founder or business owner</h3>
        <p>You need to understand your data, but enterprise tools are too expensive or complex. <strong>DataKru is for you.</strong> Start free. Use all six tools. Build insights. Then we'll talk about supporting you further.</p>
        
        <h3>You're a data engineer or practitioner</h3>
        <p>You're tired of building the same pipelines over and over. You want to ship faster. <strong>DataKru is for you.</strong> Community support. Focus on problems, not plumbing.</p>
        
        <h3>You're someone who believes in democratization</h3>
        <p>You believe great tools shouldn't be gatekept by enterprise budgets. <strong>We need you.</strong> Spread the word. Build with us.</p>
        
        <h3>You have feedback, ideas, or want to collaborate</h3>
        <p><strong>We're listening.</strong> Email: <a href="mailto:aditya.padhi@datakru.com">aditya.padhi@datakru.com</a></p>
        
        <hr>
        
        <h2>The Bigger Picture</h2>
        <p>Five years ago, you couldn't build a global startup without access to cloud computing. That would have been impossible.</p>
        <p>Today, you can't make smart business decisions without understanding your data. But it's still nearly impossible for most people.</p>
        <p>We're fixing that.</p>
        <p>Because when data and AI aren't locked behind enterprise budgets:</p>
        <ul>
            <li>→ Startups move faster</li>
            <li>→ Small businesses compete with bigger ones based on insight, not capital</li>
            <li>→ Good ideas win based on execution, not funding</li>
            <li>→ Every person with ambition has a fair shot</li>
        </ul>
        <p>That's the world we're building toward.</p>
        
        <hr>
        
        <h2>What's Next</h2>
        <p>DataKru is live in Beta. Six tools. Free to use.</p>
        <p>A full Agentic Data Platform experience will be developed by End of 2026.</p>
        <p>There will be bugs. There will be friction. There will be gaps we haven't figured out.</p>
        <p>That's exactly why we're building in public.</p>
        <p><strong>We need:</strong></p>
        <ul>
            <li>Early users (use the tools, break them, tell us what's missing)</li>
            <li>Contributors (engineers, designers, people who believe in this)</li>
            <li>Collaborators (partners, companies, communities)</li>
        </ul>
        <p><strong>Start here:</strong> <a href="https://datakru.com">datakru.com</a></p>
        <p><strong>Give feedback:</strong> <a href="mailto:aditya.padhi@datakru.com">aditya.padhi@datakru.com</a></p>
        <p><strong>Follow the journey:</strong></p>
        <ul>
            <li><strong>DataKru's Twitter:</strong> <a href="https://x.com/datakruHQ" target="_blank">@datakruHQ</a> — Journey updates, latest releases, and interesting findings</li>
            <li><strong>DataKru's LinkedIn:</strong> <a href="https://linkedin.com/company/datakruhq/" target="_blank">linkedin.com/company/datakruhq/</a> — Company updates and insights</li>
            <li><strong>Personal Twitter:</strong> <a href="https://x.com/iamaditya010" target="_blank">@iamaditya010</a> — Personal updates and thoughts</li>
        </ul>
        
        <hr>
        
        <h2>The Final Word</h2>
        <p>Data democratization isn't coming. It's happening now.</p>
        <p>And we're building it.</p>
        <p>Welcome to DataKru.</p>
        <p>Let's build something real.</p>
        
        <hr>
        
        <p><strong>Aditya Padhi</strong><br>
        Founder, DataKru<br>
        January 2, 2026</p>
        
        <p><em>P.S. We want to hear from you. What problem did you solve? What's missing? Email <a href="mailto:aditya.padhi@datakru.com">aditya.padhi@datakru.com</a>. We read every message.</em></p>
        """,
        author="Aditya Padhi",
        published_date=datetime(2026, 1, 2),
        tags=["Vision", "Data Democratization", "AI", "Open Source"],
        excerpt="DataKru = Data + Krutrim (Data and AI in Hindi). Democratizing data and AI access for everyone.",
        featured=True
    ),
]


@router.get("", response_class=HTMLResponse)
async def blog_list(request: Request, db: Session = Depends(get_db)):
    """Display list of all blog posts"""
    # Get user if logged in (optional for blog)
    user = None
    try:
        user_result = await get_user_or_none(request, db)
        if not isinstance(user_result, type(request)):
            user = user_result
    except:
        pass  # Blog is public, user not required
    
    # Sort posts by date (newest first)
    posts = sorted(SAMPLE_BLOG_POSTS, key=lambda x: x.published_date, reverse=True)
    
    return templates.TemplateResponse(
        "blogs/list.html",
        {
            "request": request,
            "posts": posts,
            "user": user,
            "title": "DataKru Blog"
        }
    )


@router.get("/{slug}", response_class=HTMLResponse)
async def blog_post(slug: str, request: Request, db: Session = Depends(get_db)):
    """Display individual blog post"""
    # Find the blog post
    post = next((p for p in SAMPLE_BLOG_POSTS if p.slug == slug), None)
    
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    # Get user if logged in (optional)
    user = None
    try:
        user_result = await get_user_or_none(request, db)
        if not isinstance(user_result, type(request)):
            user = user_result
    except:
        pass
    
    # Get related posts (same tags or recent posts)
    related_posts = [
        p for p in SAMPLE_BLOG_POSTS 
        if p.slug != slug and (set(p.tags) & set(post.tags) or True)
    ][:3]
    
    return templates.TemplateResponse(
        "blogs/post.html",
        {
            "request": request,
            "post": post,
            "related_posts": related_posts,
            "user": user,
            "title": post.title
        }
    )


@router.get("/tag/{tag}", response_class=HTMLResponse)
async def blog_by_tag(tag: str, request: Request, db: Session = Depends(get_db)):
    """Display blog posts filtered by tag"""
    # Get user if logged in (optional)
    user = None
    try:
        user_result = await get_user_or_none(request, db)
        if not isinstance(user_result, type(request)):
            user = user_result
    except:
        pass
    
    # Filter posts by tag
    posts = [
        p for p in SAMPLE_BLOG_POSTS 
        if tag.lower() in [t.lower() for t in p.tags]
    ]
    posts = sorted(posts, key=lambda x: x.published_date, reverse=True)
    
    return templates.TemplateResponse(
        "blogs/list.html",
        {
            "request": request,
            "posts": posts,
            "user": user,
            "title": f"Blog Posts - {tag}",
            "current_tag": tag
        }
    )
