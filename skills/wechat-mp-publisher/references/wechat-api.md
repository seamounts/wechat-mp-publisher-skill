# WeChat Official Account API Notes

Use official WeChat API endpoints for live operations.

## Credentials

Read credentials from environment or local JSON config:

- `WECHAT_APPID` or `WECHAT_MP_APPID`
- `WECHAT_SECRET` or `WECHAT_MP_SECRET`
- optional config file: `~/.config/wechat-mp-publisher/config.json`

Never print full secrets or tokens.

## Token

Endpoint:

```text
GET https://api.weixin.qq.com/cgi-bin/token?grant_type=client_credential&appid=APPID&secret=APPSECRET
```

The response includes `access_token` and `expires_in`. Cache the token until shortly before expiry.

## Materials

Content image endpoint:

```text
POST https://api.weixin.qq.com/cgi-bin/media/uploadimg?access_token=TOKEN
```

Use this for images inside article HTML. It returns a URL that can be inserted into content.

Permanent image material endpoint:

```text
POST https://api.weixin.qq.com/cgi-bin/material/add_material?access_token=TOKEN&type=image
```

Use this for cover images. It returns `media_id`; use that value as `thumb_media_id`.

## Drafts

Add draft:

```text
POST https://api.weixin.qq.com/cgi-bin/draft/add?access_token=TOKEN
```

List drafts:

```text
POST https://api.weixin.qq.com/cgi-bin/draft/batchget?access_token=TOKEN
```

Get draft:

```text
POST https://api.weixin.qq.com/cgi-bin/draft/get?access_token=TOKEN
```

Delete draft:

```text
POST https://api.weixin.qq.com/cgi-bin/draft/delete?access_token=TOKEN
```

## Publish

Submit publish:

```text
POST https://api.weixin.qq.com/cgi-bin/freepublish/submit?access_token=TOKEN
```

Check publish status:

```text
POST https://api.weixin.qq.com/cgi-bin/freepublish/get?access_token=TOKEN
```

WeChat's official publish page notes that from July 2025, personal accounts, unverified enterprise accounts, and accounts that do not support verification lose access to these publish-related APIs.

Official docs:

- Draft box: https://developers.weixin.qq.com/doc/offiaccount/Draft_Box/Add_draft.html
- Publish: https://developers.weixin.qq.com/doc/offiaccount/Publish/Publish.html
- Materials: https://developers.weixin.qq.com/doc/offiaccount/Asset_Management/Adding_Permanent_Assets.html

