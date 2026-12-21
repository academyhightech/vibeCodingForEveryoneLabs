# Vibe Coding for Everyone · Companion Labs

15 offline browser projects by Prof. Dr. Ismail KIRBAS · [academy/hightech](http://www.academyhightech.com)

## Using and sharing the labs

You can download, run and modify these examples privately for learning. Teachers can demonstrate them live. Share a link to this repository with your class. To republish or distribute original or modified files, get prior written permission from the rights holders via info@academyhightech.com. The [Limited Educational Use License](LICENSE) preserves GitHub viewing and forking rights and applicable legal exceptions.

## Run your first app

1. [Download all 15 labs as a ZIP](https://github.com/academyhightech/vibeCodingForEveryoneLabs/archive/refs/heads/main.zip) or choose **Code → Download ZIP**.
2. Extract the entire folder. Keep the subfolders together so that the gallery links work.
3. Open **START.html** in a desktop browser. Choose Chapter 2.
4. Enter **100.00** and **3**, then choose **Split**. Look for $33.34, $33.33 and $33.33. Try zero guests. The old shares should disappear.

The apps run locally without installation or an AI account. GitHub displays their source code. Open the extracted files to run them. Use fictional data. Chapters 6–8 try to save entries in your browser. Local file storage varies across browsers. Treat the other projects as temporary demos. Chapter 18 simulates a trial and never charges anyone.

## Find your chapter

| Chapter | App source | Browser test |
| --- | --- | --- |
| 02 | [Build Your First App](examples/ch02/split.html) | [Check](examples/ch02/check_split.py) |
| 06 | [Build a Personal Expense Tracker](examples/ch06/expenses.html) | [Check](examples/ch06/test_expenses.py) |
| 07 | [Create Your Own Habit Tracker](examples/ch07/habits.html) | [Check](examples/ch07/test_habits.py) |
| 08 | [Build a Smart To-Do List](examples/ch08/tasks.html) | [Check](examples/ch08/test_tasks.py) |
| 09 | [Create a Meal Planner](examples/ch09/meals.html) | [Check](examples/ch09/test_meals.py) |
| 10 | [Build a Personal Study Assistant](examples/ch10/study.html) | [Check](examples/ch10/test_study.py) |
| 11 | [Create a Professional Portfolio Website](examples/ch11/portfolio.html) | [Check](examples/ch11/test_portfolio.py) |
| 12 | [Build an Invoice Generator](examples/ch12/invoice.html) | [Check](examples/ch12/test_invoice.py) |
| 13 | [Create a Business Dashboard](examples/ch13/sales.html) | [Check](examples/ch13/test_sales.py) |
| 14 | [Build a Customer Management App](examples/ch14/contacts.html) | [Check](examples/ch14/test_contacts.py) |
| 15 | [Create an Online Booking System](examples/ch15/booking.html) | [Check](examples/ch15/test_booking.py) |
| 16 | [Build Your Own AI Chatbot](examples/ch16/faq.html) | [Check](examples/ch16/test_faq.py) |
| 17 | [Create an AI-Powered Document Assistant](examples/ch17/guide.html) | [Check](examples/ch17/test_guide.py) |
| 18 | [Build and Launch Your First SaaS Prototype](examples/ch18/trial.html) | [Check](examples/ch18/test_trial.py) |
| 20 | [Publish, Share, and Grow Your Applications](examples/ch20/gallery.html) | [Check](examples/ch20/test_gallery.py) |

## Optional browser tests

Install Python 3.11 or newer and Google Chrome. In a Python virtual environment, run these commands from the extracted folder.

```sh
python -m pip install playwright
python examples/ch02/check_split.py
```

For another project, substitute the Python file in the **Browser test** column. Each script launches Chrome through Playwright. The apps themselves do not need Python.
