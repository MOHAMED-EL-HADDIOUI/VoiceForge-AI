resource "aws_cloudfront_origin_access_control" "artifacts" {
  count = var.cdn_enabled ? 1 : 0

  name                              = "${var.name_prefix}-artifacts-oac"
  description                       = "Origin access control for VoiceForge static assets"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_distribution" "web_assets" {
  count = var.cdn_enabled ? 1 : 0

  enabled             = true
  is_ipv6_enabled     = true
  comment             = "VoiceForge static assets CDN"
  default_root_object = "index.html"
  aliases             = var.cdn_aliases
  price_class         = "PriceClass_100"

  origin {
    domain_name              = aws_s3_bucket.artifacts.bucket_regional_domain_name
    origin_id                = "voiceforge-artifacts-origin"
    origin_access_control_id = aws_cloudfront_origin_access_control.artifacts[0].id
  }

  default_cache_behavior {
    allowed_methods  = ["GET", "HEAD", "OPTIONS"]
    cached_methods   = ["GET", "HEAD", "OPTIONS"]
    target_origin_id = "voiceforge-artifacts-origin"

    viewer_protocol_policy = "redirect-to-https"
    compress               = true
    min_ttl                = 0
    default_ttl            = 3600
    max_ttl                = 86400

    forwarded_values {
      query_string = false
      cookies {
        forward = "none"
      }
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    acm_certificate_arn            = var.cdn_acm_certificate_arn != "" ? var.cdn_acm_certificate_arn : null
    ssl_support_method             = var.cdn_acm_certificate_arn != "" ? "sni-only" : null
    minimum_protocol_version       = var.cdn_acm_certificate_arn != "" ? "TLSv1.2_2021" : "TLSv1"
    cloudfront_default_certificate = var.cdn_acm_certificate_arn == ""
  }

  tags = merge(local.common_tags, { Name = "${var.name_prefix}-cdn" })
}

data "aws_iam_policy_document" "artifacts_bucket_cdn_access" {
  count = var.cdn_enabled ? 1 : 0

  statement {
    sid = "AllowCloudFrontReadOnly"

    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }

    actions = ["s3:GetObject"]
    resources = [
      "${aws_s3_bucket.artifacts.arn}/*",
    ]

    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.web_assets[0].arn]
    }
  }
}

resource "aws_s3_bucket_policy" "artifacts_cdn_policy" {
  count = var.cdn_enabled ? 1 : 0

  bucket = aws_s3_bucket.artifacts.id
  policy = data.aws_iam_policy_document.artifacts_bucket_cdn_access[0].json
}
