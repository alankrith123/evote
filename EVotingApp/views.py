from django.shortcuts import render, redirect
from django.template import RequestContext
from django.contrib import messages
import pymysql
from django.http import HttpResponse
from django.core.files.storage import FileSystemStorage
from django.views.decorators.csrf import csrf_exempt
import os
import glob
import json
from Blockchain import *
from Block import *
from datetime import date
import cv2
import numpy as np
import base64
import random
from datetime import datetime
from PIL import Image
from sendmail import sendmail
import random
import pickle
from homomorphic import load_or_generate_keys, encrypt_vote, tally_encrypted, decrypt_totals

# Database Configuration - read from environment (.env loaded in settings)
DB_CONFIG = {
    'host': os.environ.get('DB_HOST', '127.0.0.1'),
    'port': int(os.environ.get('DB_PORT', 3306)),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', ''),
    'database': os.environ.get('DB_NAME', 'evoting'),
    'charset': 'utf8',
}

# ensure the addparty table has an 'active' column to support deactivation/reactivation
#
def ensure_active_column():
    try:
        conn = pymysql.connect(**DB_CONFIG)
        cur = conn.cursor()
        # check if column exists
        cur.execute("SHOW COLUMNS FROM addparty LIKE 'active'")
        if cur.rowcount == 0:
            cur.execute("ALTER TABLE addparty ADD COLUMN active TINYINT(1) DEFAULT 1")
            conn.commit()
        conn.close()
    except Exception as e:
        print("Warning: could not ensure active column:", e)

# call once at import time
ensure_active_column()

global username, password, contact, email, address, aadhar
# Initialize globals so they always exist, even before Signup runs
username = password = contact = email = address = aadhar = ""

blockchain = Blockchain()
if os.path.exists('blockchain_contract.txt'):
    with open('blockchain_contract.txt', 'rb') as fileinput:
        blockchain = pickle.load(fileinput)
    fileinput.close()

# Load (or generate) the Paillier keypair for homomorphic vote encryption
he_public_key, he_private_key = load_or_generate_keys()

face_detection = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')
recognizer = cv2.face_LBPHFaceRecognizer.create()

def votepage(request):
    if request.method == 'GET':
       return render(request, 'VotePage.html', {})
    
def OTPValidation(request):
    if request.method == 'GET':
       return render(request, 'OTPValidation.html', {})
    
def generate_otp(length=4):
    digits = "0123456789"
    otp = ""
    for _ in range(length):
        otp += random.choice(digits)
    return otp

      

def AddParty(request):
    if request.method == 'GET':
       parties = []
       try:
           db_connection = pymysql.connect(**DB_CONFIG)
           db_cursor = db_connection.cursor()
           db_cursor.execute("SELECT DISTINCT partyname FROM addparty")
           rows = db_cursor.fetchall()
           parties = [row[0] for row in rows]
           db_connection.close()
       except:
           parties = []
       context = {'parties': parties}
       return render(request, 'AddParty.html', context)

def index(request):
    if request.method == 'GET':
       return render(request, 'index.html', {})

def Login(request):
    if request.method == 'GET':
       return render(request, 'Login.html', {})

def CastVote(request):
    global username
    if request.method == 'GET':
        if username and checkUser(username):
            context = {'has_voted': True, 'username': username}
            return render(request, 'UserScreen.html', context)
        return render(request, 'CastVote.html', {})
    

def Register(request):
    if request.method == 'GET':
       return render(request, 'Register.html', {})

def Admin(request):
    if request.method == 'GET':
       return render(request, 'Admin.html', {})
    
@csrf_exempt
def WebCam(request):
    if request.method == 'POST':
        try:
            body = json.loads(request.body)
            data = body.get('image', '')
            if not data or ';base64,' not in data:
                return HttpResponse("Error: no image data")
            _header, imgstr = data.split(';base64,', 1)
            img_bytes = base64.b64decode(imgstr)
            if os.path.exists("EVotingApp/static/photo/test.png"):
                os.remove("EVotingApp/static/photo/test.png")
            with open('EVotingApp/static/photo/test.png', 'wb') as f:
                f.write(img_bytes)
            print(f"[WebCam] Photo saved ({len(img_bytes)} bytes)")
            return HttpResponse("Image saved")
        except Exception as e:
            print(f"[WebCam] Error saving photo: {e}")
            return HttpResponse(f"Error: {e}")
    return HttpResponse("Method not allowed", status=405)

def checkUser(name):
    """Check if a voter has already cast a vote. Handles both encrypted (JSON) and legacy plaintext transactions."""
    flag = 0
    for i in range(1, len(blockchain.chain)):
        b = blockchain.chain[i]
        for tx in b.transactions:
            try:
                payload = json.loads(tx)
                if payload.get('type') == 'ENCRYPTED_VOTE' and payload.get('voter') == name:
                    flag = 1
                    break
            except (json.JSONDecodeError, ValueError):
                # Legacy plaintext format: "username#candidate#date"
                arr = tx.split("#")
                if arr[0] == name:
                    flag = 1
                    break
        if flag:
            break
    return flag

def getOutput(status):
    global username
    import time
    cache_buster = int(time.time())
    
    # Show user's registered face at the top
    output = '<div style="margin-bottom: 30px; padding: 20px; background: #f9fafb; border-radius: 12px; display: flex; align-items: center; gap: 20px;">'
    output += f'<div style="flex-shrink: 0;"><img src="/static/profiles/{username}.png?v={cache_buster}" style="width:100px; height:100px; object-fit:cover; border-radius:50%; border: 3px solid #3b82f6; box-shadow: 0 4px 12px rgba(59, 130, 246, 0.2);" onerror="this.style.display=\'none\';"></div>'
    output += '<div><h3 style="margin: 0 0 8px 0; color: #1f2937;">'+status+'</h3><p style="margin: 0; color: #6b7280;">Your registered identity has been verified. Please select your candidate below.</p></div></div>'
    
    # Modern table for candidates
    output += '<table class="table">'
    output+='<thead><tr><th>Candidate Name</th>'
    output+='<th>Party Name</th>'
    output+='<th>Area Name</th>'
    output+='<th>Party Image</th>'
    output+='<th>Cast Vote</th></tr></thead><tbody>'
    con = pymysql.connect(**DB_CONFIG)
    with con:
        cur = con.cursor()
        cur.execute("select * FROM addparty")
        rows = cur.fetchall()
        for row in rows:
            cname = row[0]
            pname = str(row[1])
            area = row[2]
            image = row[3]
            # Use party name for image filename with cache busting
            img_html = f'<img src="/static/parties/{pname}.png?v={cache_buster}" style="width:150px; height:150px; object-fit:cover; border-radius:8px;" '
            img_html += f'onerror="this.onerror=null; this.src=\'/static/parties/{pname}.jpg?v={cache_buster}\'; this.onerror=function(){{this.style.display=\'none\'; var span=document.createElement(\'span\'); span.textContent=\'No Image\'; this.parentNode.appendChild(span);}};">'
            output+='<tr><td>'+cname+'</td>'
            output+='<td>'+pname+'</td>'
            output+='<td>'+area+'</td>'
            output+='<td>'+img_html+'</td>'
            output+='<td><a href="FinishVote?id='+cname+'" class="btn btn-primary" style="display:inline-block; padding:8px 16px; text-decoration:none;">Vote</a></td></tr>'
    output+="</tbody></table>"        
    return output      
    

def OTPAction(request):
    if request.method == 'POST':
      global username, password, contact, email, address
      otp = request.POST.get('otp', False)
      status = 'none'
      matched_username = None
      con = pymysql.connect(**DB_CONFIG)
      with con:
        cur = con.cursor()
        cur.execute("select * FROM otp")
        rows = cur.fetchall()
        for row in rows:
            # Check if OTP matches, and get the username from the row
            if int(row[1]) == int(otp):
                status = 'success'
                matched_username = row[0]
                username = matched_username  # Set global username
                print("OTP validated for user:", username)             
                break 
      if status == 'success' and matched_username:
            print("Redirecting to vote page for user:", matched_username)        
            output = getOutput("User predicted as : "+matched_username+"<br/><br/>")
            print(output)
            context= {'data':output}            
            return render(request, 'VotePage.html', context)
      else:
            context= {'data':'Invalid OTP'}
            return render(request, 'OTPValidation.html', context) 
      

def DeactivateParty(request):
    if request.method == 'GET':
        cname = request.GET.get('id', False)
        if cname:
            conn = pymysql.connect(**DB_CONFIG)
            cur = conn.cursor()
            cur.execute("UPDATE addparty SET active=0 WHERE candidatename=%s", (cname,))
            conn.commit()
            conn.close()
        return ViewParty(request)


def ReactivateParty(request):
    if request.method == 'GET':
        cname = request.GET.get('id', False)
        if cname:
            conn = pymysql.connect(**DB_CONFIG)
            cur = conn.cursor()
            cur.execute("UPDATE addparty SET active=1 WHERE candidatename=%s", (cname,))
            conn.commit()
            conn.close()
        return ViewParty(request)


def DeleteParty(request):
    if request.method == 'GET':
        cname = request.GET.get('id', False)
        if cname:
            conn = pymysql.connect(**DB_CONFIG)
            cur = conn.cursor()
            cur.execute("DELETE FROM addparty WHERE candidatename=%s", (cname,))
            conn.commit()
            conn.close()
            # also remove image files
            folder = 'EVotingApp/static/parties/'
            for ext in ['.png', '.jpg', '.jpeg']:
                path = os.path.join(folder, cname+ext)
                if os.path.exists(path):
                    os.remove(path)
        return ViewParty(request)


def FinishVote(request):
    if request.method == 'GET':
        global username
        cname = request.GET.get('id', False)
        today = date.today()

        # Fetch the full candidate list so we can build the one-hot encrypted vector
        try:
            con = pymysql.connect(**DB_CONFIG)
            with con:
                cur = con.cursor()
                cur.execute("SELECT candidatename FROM addparty WHERE active=1")
                candidate_list = [row[0] for row in cur.fetchall()]
        except Exception as e:
            print(f"[FinishVote] DB error fetching candidates: {e}")
            candidate_list = [cname]

        # Homomorphic encryption: encrypt a one-hot vote vector
        encrypted_votes = encrypt_vote(cname, candidate_list, he_public_key)

        transaction = json.dumps({
            'type': 'ENCRYPTED_VOTE',
            'voter': str(username),
            'date': str(today),
            'votes': encrypted_votes,
        })

        blockchain.add_new_transaction(transaction)
        blockchain.mine()

        b = blockchain.chain[-1]

        # ── Console proof ──────────────────────────────────────────────
        print("\n" + "="*65)
        print("  VOTE CAST — HOMOMORPHIC ENCRYPTION + MERKLE PROOF")
        print("="*65)
        print(f"  Voter    : {username}")
        print(f"  Chose    : {cname}")
        print(f"  Date     : {today}")
        print()
        print("  [PAILLIER ONE-HOT ENCRYPTED VOTE VECTOR]")
        for candidate, enc in encrypted_votes.items():
            label = "1 (voted)" if candidate == cname else "0 (not voted)"
            ct_snippet = enc['ciphertext'][:40] + "..."
            print(f"    {candidate:20s} => plaintext={label}")
            print(f"    {'':20s}    ciphertext={ct_snippet}")
        print()
        print("  [BLOCK SEALED WITH PROOF-OF-WORK]")
        print(f"    Block #      : {b.index}")
        print(f"    Merkle Root  : {b.merkle_root}")
        print(f"    Prev Hash    : {b.previous_hash[:40]}...")
        print(f"    Block Hash   : {b.hash}")
        print(f"    Nonce        : {b.nonce}")
        print("="*65 + "\n")
        # ───────────────────────────────────────────────────────────────

        blockchain.save_object(blockchain, 'blockchain_contract.txt')
        return redirect('index')
    
def getUserImages():
    names = []
    ids = []
    faces = []
    dataset = "EVotingApp/static/profiles"
    count = 0
    for root, dirs, directory in os.walk(dataset):
        for j in range(len(directory)):
            pilImage = Image.open(root+"/"+directory[j]).convert('L')
            imageNp = np.array(pilImage,'uint8')
            name = os.path.splitext(directory[j])[0]
            names.append(name)
            faces.append(imageNp)
            ids.append(count)
            count = count + 1
    print(str(names)+" "+str(ids))        
    return names, ids, faces        


def getName(predict, ids, names):
    name = "Unable to get name"
    for i in range(len(ids)):
        if ids[i] == predict:
            name = names[i]
            break
    return name    

def ValidateUser(request):
    if request.method == 'POST':
        global username
        status = "Face not clear. Please retake and then refresh."
        img = cv2.imread('EVotingApp/static/photo/test.png')
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        face_component = None
        faces = face_detection.detectMultiScale(img,scaleFactor=1.1,minNeighbors=5,minSize=(30,30),flags=cv2.CASCADE_SCALE_IMAGE)
        status = "Face not clear. Please retake and then refresh."
        #for (x, y, w, h) in faces:
        #    face_component = gray[y:y+h, x:x+w]
        if len(faces) == 0:
            context= {'data':'No face detected. Please ensure your face is clearly visible and try again.'}
            return render(request, 'CastVote.html', context)
        faces = sorted(faces, reverse=True,key=lambda x: (x[2] - x[0]) * (x[3] - x[1]))[0]
        (fX, fY, fW, fH) = faces
        face_component = gray[fY:fY + fH, fX:fX + fW]
        if face_component is not None:
            names, ids, faces = getUserImages()
            recognizer.train(faces, np.asarray(ids))
            predict, conf = recognizer.predict(face_component)
            print(str(predict)+" === "+str(conf))
            if(conf < 80):
                validate_user = getName(predict, ids, names)
                print(str(validate_user)+" "+str(username))
                if validate_user == username:
                    status = "success"
        else:
            status = "Face not clear. Please retake and then refresh."
        if status == "success":
            flag = checkUser(username)
            if flag == 0:                
                otp = generate_otp()
                print(otp)
                db_connection1 = pymysql.connect(**DB_CONFIG)
                db_cursor1 = db_connection1.cursor()
                student_sql_query1 ="select email FROM register where username='"+username+"'"
                db_cursor1.execute(student_sql_query1)
                db_connection1.commit()  
                rows = db_cursor1.fetchall()
                user_email = rows[0][0]
                print(f"User email: {user_email}")
                
                # Send OTP via email
                email_sent = sendmail(user_email, otp)
                
                # Store OTP in database regardless of email status
                db_connection = pymysql.connect(**DB_CONFIG)
                db_cursor = db_connection.cursor()
                student_sql_query = "INSERT INTO otp(username,otp) VALUES('"+username+"','"+otp+"')"
                db_cursor.execute(student_sql_query)
                db_connection.commit()
                
                if email_sent:
                    context= {'data':'Welcome '+username+'. OTP sent to your email.'}
                else:
                    # If email fails, show OTP on screen for testing
                    context= {'data':'Welcome '+username+'. Email failed. Your OTP is: '+otp+' (Check console for details)'}
                    print(f"[WARNING] EMAIL FAILED - OTP for {username}: {otp}")
                
                return render(request, 'OTPValidation.html', context)
               # return render(request, 'VotePage.html', context)
            else:
                context = {
                    'data': "You already casted your vote",
                    'has_voted': True,
                    'username': username,
                }
            return render(request, 'UserScreen.html', context)
        else:
            context= {'data':status}
            return render(request, 'CastVote.html', context)
        

def getCount(name):
    """Count votes for a candidate. Handles both encrypted (JSON) and legacy plaintext transactions."""
    count = 0
    for i in range(1, len(blockchain.chain)):
        b = blockchain.chain[i]
        for tx in b.transactions:
            try:
                payload = json.loads(tx)
                # Encrypted votes: can only be accurately counted via homomorphic tally; skip here
            except (json.JSONDecodeError, ValueError):
                arr = tx.split("#")
                if len(arr) > 1 and arr[1] == name:
                    count += 1
    return count

#finding party
def find_party_image(cname, image):
    """Find the actual image filename by scanning the parties folder"""
    party_folder = 'EVotingApp/static/parties/'
    
    # Images are stored by candidate name - try exact match first, then case-insensitive
    candidates_to_try = [cname, image, cname.lower(), image.lower()]
    
    for candidate in candidates_to_try:
        
        files = glob.glob(f"{party_folder}{candidate}.*")
        if files:
            filename = os.path.basename(files[0])
            print(f"DEBUG: Found image {filename} for candidate {cname}")
            return filename
    
    print(f"DEBUG: No image found for candidate {cname} in {party_folder}")
    return None

def ViewVotes(request):
    if request.method == 'GET':
        import time
        cache_buster = int(time.time())
        
        con = pymysql.connect(**DB_CONFIG)
        with con:
            cur = con.cursor()
            cur.execute("select * FROM addparty WHERE active=1")
            rows = cur.fetchall()

        candidate_list = [row[0] for row in rows]
        plaintext_counts = {c: 0 for c in candidate_list}

        # Count both encrypted AND legacy plaintext votes
        try:
            # 1. Try homomorphic tally for encrypted votes (may fail if key mismatch)
            try:
                enc_totals = tally_encrypted(blockchain.chain, candidate_list, he_public_key)
                encrypted_counts = decrypt_totals(enc_totals, he_private_key)
                
                # Validate decrypted values - if they're huge numbers, there's a key mismatch
                # Valid vote counts should be small positive integers
                is_valid = all(isinstance(v, int) and 0 <= v < 10000 for v in encrypted_counts.values())
                if not is_valid:
                    print("[ViewVotes] WARNING: Encrypted vote decryption failed (key mismatch), ignoring encrypted votes")
                    encrypted_counts = {c: 0 for c in candidate_list}
            except Exception as e:
                print(f"[ViewVotes] Homomorphic decryption error: {e}, ignoring encrypted votes")
                encrypted_counts = {c: 0 for c in candidate_list}
            
            # 2. Count legacy plaintext votes (format: "username#candidate#date")
            legacy_counts = {}
            for i in range(1, len(blockchain.chain)):
                b = blockchain.chain[i]
                for tx in b.transactions:
                    try:
                        # Try to parse as JSON (encrypted vote)
                        payload = json.loads(tx)
                        # Skip encrypted votes (already counted above)
                    except (json.JSONDecodeError, ValueError):
                        # Legacy plaintext format: "username#candidate#date"
                        arr = tx.split("#")
                        if len(arr) >= 2:
                            candidate = arr[1]
                            legacy_counts[candidate] = legacy_counts.get(candidate, 0) + 1
            
            # 3. Combine both counts (ONLY for active database candidates)
            plaintext_counts = {}
            for c in candidate_list:  # Only count votes for active DB candidates
                plaintext_counts[c] = encrypted_counts.get(c, 0) + legacy_counts.get(c, 0)

            # ── Console proof ──────────────────────────────────────────
            print("\n" + "="*65)
            print("  VOTE TALLY — ACTIVE CANDIDATES ONLY")
            print("="*65)
            print(f"  Blockchain length : {len(blockchain.chain)} blocks")
            print(f"  Active Candidates : {candidate_list}")
            print()
            
            # Check if encrypted counts are valid
            has_valid_encrypted = any(v > 0 for v in encrypted_counts.values())
            
            if has_valid_encrypted:
                print("  [ENCRYPTED VOTES (Homomorphic Decryption)]")
                for c in candidate_list:
                    count = encrypted_counts.get(c, 0)
                    print(f"    {c:20s} => {count} encrypted vote(s)")
            else:
                print("  [ENCRYPTED VOTES: SKIPPED (key mismatch detected)]")
            
            print()
            print("  [LEGACY PLAINTEXT VOTES (for active candidates)]")
            for c in candidate_list:
                count = legacy_counts.get(c, 0)
                print(f"    {c:20s} => {count} plaintext vote(s)")
            print()
            print("  [TOTAL VOTES (Combined, Active Candidates Only)]")
            for c, count in sorted(plaintext_counts.items(), key=lambda x: x[1], reverse=True):
                print(f"    {c:20s} => {count} total vote(s)")
            
            # Show ignored votes for candidates not in DB
            ignored_candidates = set(legacy_counts.keys()) - set(candidate_list)
            if ignored_candidates:
                print()
                print("  [IGNORED VOTES (candidates not in database)]")
                for c in ignored_candidates:
                    count = legacy_counts.get(c, 0)
                    print(f"    {c:20s} => {count} vote(s) (not counted)")
            
            print()
            print("  [MERKLE AUDIT TRAIL — ALL BLOCKS]")
            for blk in blockchain.chain:
                mr = getattr(blk, 'merkle_root', 'N/A')
                print(f"    Block {blk.index:3d} | txs={len(blk.transactions)} | merkle={mr[:32]}...")
            print("="*65 + "\n")
            # ───────────────────────────────────────────────────────────

        except Exception as e:
            print(f"[ViewVotes] Vote counting error: {e}")
            import traceback
            traceback.print_exc()
            plaintext_counts = {c: 0 for c in candidate_list}

        output = '<table class="table">'
        output += '<thead><tr><th>Candidate Name</th><th>Party Name</th><th>Area Name</th>'
        output += '<th>Image</th><th>Vote Count (Total)</th></tr></thead><tbody>'

        # Create a map of candidate info from database
        db_candidates = {}
        for row in rows:
            db_candidates[row[0]] = {
                'party': str(row[1]),
                'area': row[2],
                'image': row[3]
            }

        # Show only active database candidates (sorted by vote count)
        sorted_candidates = sorted(plaintext_counts.items(), key=lambda x: x[1], reverse=True)
        for cname, count in sorted_candidates:
            info = db_candidates[cname]  # Only DB candidates are in plaintext_counts now
            pname = info['party']
            area = info['area']
            image = info['image']
            img_file = find_party_image(cname, image)
            if img_file:
                img_src = f'/static/parties/{img_file}?v={cache_buster}'
                img_html = (f'<img src="{img_src}" style="width:150px;height:150px;object-fit:cover;border-radius:8px;" '
                            f'onerror="this.onerror=null;this.style.display=\'none\';var span=document.createElement(\'span\');span.textContent=\'No Image\';span.style.color=\'#999\';this.parentNode.appendChild(span);">')
            else:
                img_html = '<span style="color:#999;font-size:0.9rem;">No Image</span>'
            
            output += f'<tr><td>{cname}</td><td>{pname}</td><td>{area}</td><td>{img_html}</td><td><strong>{count}</strong></td></tr>'

        output += '</tbody></table>'

        # Blockchain ledger summary: Collapsible accordion
        output += '''
        <div style="margin-top:32px;">
            <details style="border: 1px solid rgba(255,255,255,0.1); border-radius: 12px; background: rgba(255,255,255,0.02); overflow: hidden;">
                <summary style="padding: 20px; cursor: pointer; font-size: 1.25rem; font-weight: 600; background: rgba(139, 92, 246, 0.1); user-select: none; display: flex; align-items: center; gap: 12px;">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="transition: transform 0.2s;">
                        <polyline points="9 18 15 12 9 6"></polyline>
                    </svg>
                    <span>🔗 Blockchain Ledger (Merkle Audit Trail)</span>
                    <span style="margin-left: auto; font-size: 0.875rem; opacity: 0.7; font-weight: 400;">Click to expand</span>
                </summary>
                <div style="padding: 20px;">
                    <p style="margin: 0 0 20px 0; color: #9ca3af; font-size: 0.95rem;">
                        Each block in the blockchain contains a Merkle root that cryptographically proves the integrity of all transactions within it.
                    </p>
                    <table class="table">
                        <thead>
                            <tr>
                                <th>Block #</th>
                                <th>Merkle Root</th>
                                <th>Block Hash</th>
                                <th>Tx Count</th>
                            </tr>
                        </thead>
                        <tbody>
        '''
        
        for b in blockchain.chain:
            mr = getattr(b, 'merkle_root', 'N/A')
            output += (f'<tr><td>{b.index}</td>'
                       f'<td style="font-family:monospace;font-size:0.75rem;">{mr}</td>'
                       f'<td style="font-family:monospace;font-size:0.75rem;">{b.hash[:32]}...</td>'
                       f'<td>{len(b.transactions)}</td></tr>')
        
        output += '''
                        </tbody>
                    </table>
                </div>
            </details>
        </div>
        
        <style>
            details > summary::-webkit-details-marker {
                display: none;
            }
            details[open] > summary svg {
                transform: rotate(90deg);
            }
            details > summary:hover {
                background: rgba(139, 92, 246, 0.15);
            }
        </style>
        '''

        context = {'data': output}
        return render(request, 'ViewVotes.html', context)    
            
def ViewParty(request):
    if request.method == 'GET':
        import time
        cache_buster = int(time.time())
        
        output = '<table class="table">'
        output+='<thead><tr><th>Candidate Name</th>'
        output+='<th>Party Name</th>'
        output+='<th>Area Name</th>'
        output+='<th>Status</th>'
        output+='<th>Image</th>'
        output+='<th>Actions</th></tr></thead><tbody>'
        con = pymysql.connect(**DB_CONFIG)
        with con:
            cur = con.cursor()
            cur.execute("select * FROM addparty")
            rows = cur.fetchall()
            for row in rows:
                cname = row[0]
                pname = str(row[1])
                area = row[2]
                image = row[3]
                # Find the actual image file using helper function
                img_file = find_party_image(cname, image)
                if img_file:
                    img_src = f'/static/parties/{img_file}?v={cache_buster}'
                    img_html = '<img src="'+img_src+'" style="width:150px; height:150px; object-fit:cover; border-radius:8px;" '
                    img_html += 'onerror="this.onerror=null;this.style.display=\'none\';var span=document.createElement(\'span\');span.textContent=\'No Image\';span.style.color=\'#999\';this.parentNode.appendChild(span);">'
                else:
                    img_html = '<span style="color:#999;font-size:0.9rem;">No Image</span>'
                status_text = 'Active' if row[4] == 1 else 'Inactive'
                # action links
                edit_link = '<a href="EditParty?id='+cname+'" class="btn btn-primary" style="margin-right: 8px;">Edit</a>'
                if row[4] == 1:
                    action_link = edit_link + '<a href="DeactivateParty?id='+cname+'" class="btn btn-warning">Deactivate</a>'
                else:
                    action_link = edit_link + '<a href="ReactivateParty?id='+cname+'" class="btn btn-success">Reactivate</a>'
                action_link += ' <a href="DeleteParty?id='+cname+'" class="btn btn-danger" onclick="return confirm(\'Delete this party?\')">Delete</a>'
                output+='<tr><td>'+cname+'</td>'
                output+='<td>'+pname+'</td>'
                output+='<td>'+area+'</td>'
                output+='<td>'+status_text+'</td>'
                output+='<td>'+img_html+'</td>'
                output+='<td>'+action_link+'</td></tr>'
        output+="</tbody></table>"        
        context= {'data':output}
        return render(request, 'ViewParty.html', context)    

def EditParty(request):
    if request.method == 'GET':
        cname = request.GET.get('id', False)
        if not cname:
            return redirect('ViewParty')
        
        con = pymysql.connect(**DB_CONFIG)
        with con:
            cur = con.cursor()
            cur.execute("SELECT * FROM addparty WHERE candidatename=%s", (cname,))
            row = cur.fetchone()
            
        if row:
            # Determine the actual image filename
            image_name = row[3] if row[3] else row[0]
            
            # Try to find the actual file
            img_file = find_party_image(row[0], image_name)
            if img_file:
                image_display = img_file
            else:
                image_display = image_name + '.png'
            
            candidate = {
                'name': row[0],
                'party': row[1],
                'area': row[2],
                'image': image_display
            }
            print(f"[EditParty] Loading candidate: {candidate}")
            
            # Add timestamp for cache busting
            import time
            context = {
                'candidate': candidate,
                'timestamp': int(time.time())
            }
            return render(request, 'EditParty.html', context)
        else:
            return redirect('ViewParty')


def UpdatePartyAction(request):
    if request.method == 'POST':
        old_name = request.POST.get('old_name', False)
        new_name = request.POST.get('t1', False)
        pname = request.POST.get('t2', False)
        area = request.POST.get('t3', False)
        
        print(f"[UpdatePartyAction] Updating: {old_name} -> {new_name}")
        print(f"[UpdatePartyAction] Party: {pname}, Area: {area}")
        print(f"[UpdatePartyAction] File in request: {'t4' in request.FILES}")
        
        try:
            # Handle photo upload (optional)
            if 't4' in request.FILES and request.FILES['t4']:
                myfile = request.FILES['t4']
                print(f"[UpdatePartyAction] New file uploaded: {myfile.name}, size: {myfile.size} bytes")
                
                # Target path for the new image
                target_path = 'EVotingApp/static/parties/' + new_name + '.png'
                abs_target_path = os.path.abspath(target_path)
                
                print(f"[UpdatePartyAction] Target path: {abs_target_path}")
                
                # Delete existing image at target location if it exists
                if os.path.exists(target_path):
                    os.remove(target_path)
                    print(f"[UpdatePartyAction] Deleted existing file: {target_path}")
                
                # If name changed, also delete old image
                if old_name != new_name:
                    old_img_path = 'EVotingApp/static/parties/' + old_name + '.png'
                    if os.path.exists(old_img_path):
                        os.remove(old_img_path)
                        print(f"[UpdatePartyAction] Deleted old file: {old_img_path}")
                
                # Write the new image directly (avoids FileSystemStorage's random suffix issue)
                with open(target_path, 'wb+') as destination:
                    for chunk in myfile.chunks():
                        destination.write(chunk)
                
                print(f"[UpdatePartyAction] Successfully saved new file to: {target_path}")
                print(f"[UpdatePartyAction] File exists after save: {os.path.exists(target_path)}")
                
                image_name = new_name
            else:
                print("[UpdatePartyAction] No new file uploaded, keeping existing image")
                # Keep existing image, but rename if candidate name changed
                if old_name != new_name:
                    old_path = 'EVotingApp/static/parties/' + old_name + '.png'
                    new_path = 'EVotingApp/static/parties/' + new_name + '.png'
                    if os.path.exists(old_path):
                        # Delete target if exists
                        if os.path.exists(new_path):
                            os.remove(new_path)
                        os.rename(old_path, new_path)
                        print(f"[UpdatePartyAction] Renamed: {old_path} -> {new_path}")
                image_name = new_name
            
            # Update database
            db_connection = pymysql.connect(**DB_CONFIG)
            db_cursor = db_connection.cursor()
            
            if old_name == new_name:
                # Just update party and area
                update_query = "UPDATE addparty SET partyname=%s, areaname=%s, image=%s WHERE candidatename=%s"
                db_cursor.execute(update_query, (pname, area, image_name, old_name))
                print(f"[UpdatePartyAction] Updated (same name): {db_cursor.rowcount} rows")
            else:
                # Update all fields including name
                update_query = "UPDATE addparty SET candidatename=%s, partyname=%s, areaname=%s, image=%s WHERE candidatename=%s"
                db_cursor.execute(update_query, (new_name, pname, area, image_name, old_name))
                print(f"[UpdatePartyAction] Updated (name changed): {db_cursor.rowcount} rows")
            
            db_connection.commit()
            db_connection.close()
            
            # Redirect on success (even if rowcount is 0, which can happen if values didn't change)
            print("[UpdatePartyAction] Update successful, redirecting to ViewParty")
            return redirect('ViewParty')
            
        except Exception as e:
            print(f"[UpdatePartyAction] ERROR: {e}")
            import traceback
            traceback.print_exc()
            
            candidate = {
                'name': new_name,
                'party': pname,
                'area': area,
                'image': new_name + '.png'
            }
            context = {'candidate': candidate, 'data': f'Error updating candidate: {str(e)}'}
            return render(request, 'EditParty.html', context)


def AddPartyAction(request):
    if request.method == 'POST':
      cname = request.POST.get('t1', False)
      pname = request.POST.get('t2', False)
      area = request.POST.get('t3', False)
      myfile = request.FILES['t4']

      fs = FileSystemStorage()
      filename = fs.save('EVotingApp/static/parties/'+cname+'.png', myfile)
      
      db_connection = pymysql.connect(**DB_CONFIG)
      db_cursor = db_connection.cursor()
      student_sql_query = "INSERT INTO addparty(candidatename,partyname,areaname,image,active) VALUES('"+cname+"','"+pname+"','"+area+"','"+cname+"',1)"
      db_cursor.execute(student_sql_query)
      db_connection.commit()
      print(db_cursor.rowcount, "Record Inserted")
      if db_cursor.rowcount == 1:
       context= {'data':'Party Details Added'}
       return render(request, 'AddParty.html', context)
      else:
       context= {'data':'Error in adding party details'}
       return render(request, 'AddParty.html', context)    

def CaptureFaceView(request):
    err = request.GET.get('err', '')
    messages_map = {
        'nophoto': 'No photo found. Please click "Scan Identity" first before submitting.',
        'noface':  'No face detected in the photo. Make sure your face is clearly visible and try again.',
    }
    error = messages_map.get(err, '')
    return render(request, 'CaptureFace.html', {'data': error})

def saveSignup(request):
    print(f"\n{'='*60}")
    print(f"[saveSignup] called — method={request.method}")
    if request.method == 'POST':
        global username, password, contact, email, address, aadhar
        print(f"[saveSignup] globals — username={username!r} email={email!r}")

        photo_path = 'EVotingApp/static/photo/test.png'
        photo_exists = os.path.exists(photo_path)
        print(f"[saveSignup] test.png exists={photo_exists}")

        img = cv2.imread(photo_path)
        print(f"[saveSignup] cv2.imread result={'OK' if img is not None else 'None (FAILED)'}")

        if img is None:
            print("[saveSignup] REDIRECT -> CaptureFaceView (no photo)")
            return redirect('/CaptureFace.html?err=nophoto')

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        face_component = None
        faces = face_detection.detectMultiScale(gray, 1.3, 5)
        print(f"[saveSignup] faces detected: {len(faces)}")
        for (x, y, w, h) in faces:
            face_component = img[y:y+h, x:x+w]

        if face_component is None:
            print("[saveSignup] REDIRECT -> CaptureFaceView (no face in photo)")
            return redirect('/CaptureFace.html?err=noface')

        print(f"[saveSignup] face extracted OK, size={face_component.shape}")
        try:
            cv2.imwrite('EVotingApp/static/profiles/' + str(username) + '.png', face_component)
            db_connection = pymysql.connect(**DB_CONFIG)
            db_cursor = db_connection.cursor()
            db_cursor.execute(
                "INSERT INTO register(username,password,contact,aadhar,email,address) VALUES (%s,%s,%s,%s,%s,%s)",
                (
                    str(username) if username else "",
                    str(password) if password else "",
                    str(contact) if contact else "",
                    str(aadhar) if aadhar else "",
                    str(email) if email else "",
                    str(address) if address else "",
                ),
            )
            db_connection.commit()
            print(f"[saveSignup] DB insert rows={db_cursor.rowcount}")
            if db_cursor.rowcount == 1:
                print("[saveSignup] SUCCESS -> redirect to /Register.html?status=registered")
                return redirect('/Register.html?status=registered')
            else:
                print("[saveSignup] FAILED (rowcount != 1) -> redirect to failed")
                return redirect('/Register.html?status=failed')
        except Exception as e:
            print(f"[saveSignup] EXCEPTION: {e}")
            return redirect(f'/Register.html?status=failed&err={str(e)[:60]}')
    print(f"[saveSignup] non-POST request, ignoring")
    return redirect('Register')


def Signup(request):
    if request.method == 'POST':
      global username, password, contact, email, address, aadhar
      username = request.POST.get('username', False)
      password = request.POST.get('password', False)
      contact = request.POST.get('contact', False)
      aadhar = request.POST.get('aadhar', False)
      email = request.POST.get('email', False)
      address = request.POST.get('address', False)
      
      # Check if aadhar already exists
      try:
          con = pymysql.connect(**DB_CONFIG)
          with con:
              cur = con.cursor()
              cur.execute("SELECT aadhar FROM register WHERE aadhar = %s", (aadhar,))
              if cur.fetchone():
                  context = {'data': 'Aadhar number already registered. Please use a different one.'}
                  return render(request, 'Register.html', context)
      except Exception as e:
          print(f"Database error during signup: {e}")
      
      context= {'data':'Capture Your face'}
      return render(request, 'CaptureFace.html', context)
      
def AdminLogin(request):
    if request.method == 'POST':
        global username
        username = request.POST.get('username', False)
        password = request.POST.get('password', False)
        if username == os.environ.get('ADMIN_USERNAME', 'admin') and password == os.environ.get('ADMIN_PASSWORD', 'admin'):
            context= {'data':'Welcome '+username}
            return render(request, 'AdminScreen.html', context)
        else:
            context= {'data':'Invalid login details'}
            return render(request, 'Admin.html', context)

def UserLogin(request):
    if request.method == 'POST':
        global username
        username = request.POST.get('username', False)
        password = request.POST.get('password', False)
        status = 'none'
        con = pymysql.connect(**DB_CONFIG)
        with con:
            cur = con.cursor()
            cur.execute("select * FROM register")
            rows = cur.fetchall()
            for row in rows:
                if row[0] == username and row[1] == password:
                    db_connection1 = pymysql.connect(**DB_CONFIG)
                    db_cursor1 = db_connection1.cursor()
                    student_sql_query1 = "delete from otp"
                    db_cursor1.execute(student_sql_query1)
                    db_connection1.commit()
                    status = 'success'
                    break
        if status == 'success':
            has_voted = checkUser(username) == 1
            context = {
                'data': '<center><font size="3" color="white">WELCOME '+username+'<br/><br/><br/><br/><br/>',
                'has_voted': has_voted,
                'username': username,
            }
            return render(request, 'UserScreen.html', context)
        else:
            context= {'data':'Invalid login details'}
            return render(request, 'Login.html', context)





        
            
