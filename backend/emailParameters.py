# emailParameters.py
def show_email_parameter(email_data):
    if not email_data:
        return []
    email_parameters = []
    for i, email in enumerate(email_data):
        email_parameters.append({
            "Email_ID": email.get("email_id"),
            "Email": i + 1,
            "Headers": email.get('headers'),
            "Body": email.get('body'),
            "Links": email.get('link_count'),
            "Attachments": email.get('attachment_count')
        })
    return email_parameters
