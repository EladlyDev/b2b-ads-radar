# B2B Ads Radar

Recent LinkedIn ads from about 50 well-known software brands (HubSpot, Salesforce, Notion, Stripe, Datadog and more): headlines, ad copy, formats and calls to action, refreshed every day:
**https://eladlydev.github.io/b2b-ads-radar/**

A free swipe file for B2B marketers. Every ad links to its page in LinkedIn's public Ad Library.

## How it works

`build.py` runs the [LinkedIn Ad Library Monitor](https://apify.com/eladlydev/linkedin-ad-library-monitor) Actor on Apify once for all brands (exact advertiser name, last 30 days), then writes plain HTML into `docs/`, which is published to GitHub Pages. Standard library only.

```bash
APIFY_TOKEN=... python3 build.py
```

To track your own competitors or keywords, get every ad instead of a sample, or be alerted when a new ad appears, run the Actor yourself.

Independent project, not affiliated with LinkedIn or the advertisers shown. Ad texts belong to their advertisers.
