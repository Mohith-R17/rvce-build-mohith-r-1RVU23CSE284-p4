# P4. Pincode serviceability API

Data files in this folder: `p4_pincodes.csv`

Before a seller books a shipment, our system checks whether we deliver to that pincode and whether cash on delivery is allowed for the order amount.

Build a small HTTP API with one endpoint, for example `GET /serviceability?pincode=560034&cod_amount=1200`, that returns JSON saying whether the pincode is serviceable, whether COD is allowed for that amount, and a reason when the answer is no. Load the data from the CSV file. SUBMIT.md must give one exact URL the panel can open in a browser to try it.

## Rules

- You have **1 hour**. Any language, any AI tool.  
- Streamlit or plain Flask are good options, but any stack is fine. No marks for styling.  
- Data files must load from your repo folder, not from fixed paths on your laptop.  
- Create a **public GitHub repo** named `rvce-build-<your-name>-<student-id>-p4` and paste its link in the shared sheet **by the end of the build window**. Commits after the window ends do not count.  
- Commit as you go: at least **3 commits**, not one upload at the end.  
- This problem is **deliberately incomplete**. Assumptions must be **yours, not the AI's**. AI may implement, it may not decide.  
- **Declare first:** your FIRST commit must be an `ASSUMPTIONS.md` file listing the calls you are making on the open points you spotted, nothing else. Code in the first commit voids the declaration.  
- Your `SUBMIT.md` must have five short sections: **How to run** (one command plus the exact URL), **My first prompt** (exact words plus tool name), **Assumptions I made**, **One thing the AI got wrong and how I caught it**, **One bug I hit and how I fixed it**, **What I would do with more time**.  
- Only calls naming real row IDs score. Generic lines like assumed clean data score zero.

## Words you need

- **Pincode:** the 6-digit Indian postal code of an address.  
- **COD (cash on delivery):** the customer pays when the parcel arrives, in cash or by UPI.