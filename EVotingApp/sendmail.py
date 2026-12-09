import os
import smtplib

def sendmail(toemail,otp):
    TO = toemail
    SUBJECT = 'otp'
    TEXT ="OTP:" + otp 
     
    print(TEXT)
    # Gmail Sign In - read from environment (.env loaded by settings)
    gmail_sender = os.environ.get("EMAIL_SENDER", "")
    gmail_passwd = os.environ.get("EMAIL_PASSWORD", "")

    server = smtplib.SMTP('smtp.gmail.com', 587)
    server.ehlo()
    server.starttls()
    server.login(gmail_sender, gmail_passwd)

    BODY = '\r\n'.join(['To: %s' % TO,
                        'From: %s' % gmail_sender,
                        'Subject: %s' % SUBJECT,
                        '', TEXT])

    try:
        server.sendmail(gmail_sender, [TO], BODY)
        print ('email sent')
    except:
        print ('error sending mail')

    server.quit()
