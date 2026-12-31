---
layout: post
title:  "How to copy S3 bucket from one AWS account to the other"
description: "Copy an S3 bucket from one AWS account to another: grant cross-account read access with a bucket policy, then sync with aws s3 sync."
categories: [cloud]
tags: [aws, s3, storage, migration]
---

Copying an S3 bucket from one AWS account to another takes two things: read access on the source bucket for the destination account, and a sync of the data. This post walks through both — a bucket policy statement on the source, and a single `aws s3 sync` command.


1. Allow `ListBucket`, `GetObjectTagging`, and `GetObject` access on the source bucket for the destination account. This 
   can be done by adding this statement to the source bucket's "Bucket policy";
   ```json
   {
       "Sid": "Any_name_to_identify_the_purpose_of_this_statement",
       "Effect": "Allow",
       "Principal": {
           "AWS": "arn:aws:iam::DESTINATION_AWS_ACCOUNT_NUMBER:root"
       },
       "Action": [
           "s3:ListBucket",
           "s3:GetObject",
           "s3:GetObjectTagging"
       ],
       "Resource": [
           "arn:aws:s3:::SOURCE_BUCKET_NAME/*",
           "arn:aws:s3:::SOURCE_BUCKET_NAME"
       ]
    }
    ```
    Replace bucket names and the account number in policy file before applying.
2. Log in to the AWS console using the destination account's credentials.
3. Create the destination bucket if it is not created already.
4. Open AWS CloudShell and issue this command; OR use AWS CLI if already installed.
   ```shell
   aws s3 sync s3://SOURCE_BUCKET_NAME s3://DESTINATION_BUCKET_NAME
   ```
5. This command may take some time depending upon the amount of data being transferred. Once the command execution is
   complete, the transfer is done. If for some reason the command execution gets interrupted, it can be repeated to copy 
   over the missing files. https://docs.aws.amazon.com/cli/latest/reference/s3/sync.html
