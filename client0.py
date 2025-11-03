import base64
import json
import os
import requests
import pandas as pd
import numpy as np

# Sample CSV data for demonstration
SAMPLE_CSV_DATA = """patient_id,duration,event,treatment,age,gender,stage
1,12.5,1,A,45,M,I
2,8.2,1,B,52,F,II
3,15.0,0,A,38,M,I
4,6.1,1,B,61,F,III
5,20.3,0,A,42,M,II
6,9.8,1,A,55,F,II
7,11.2,1,B,48,M,III
8,18.5,0,B,39,F,I
9,7.3,1,A,58,M,III
10,14.7,0,B,44,F,II
11,5.9,1,A,62,M,III
12,16.8,0,B,41,F,I
13,10.4,1,A,49,M,II
14,13.1,0,B,53,F,II
15,8.9,1,A,56,M,III
16,19.2,0,B,37,F,I
17,6.7,1,A,59,M,III
18,12.8,0,B,43,F,II
19,9.5,1,A,51,M,II
20,17.3,0,B,40,F,I
"""

def create_sample_csv():
    """Create a sample CSV file for testing."""
    with open("survival_data.csv", "w") as f:
        f.write(SAMPLE_CSV_DATA)
    print("✅ Created sample survival_data.csv")

def encode_file_for_snekbox(filepath):
    """Encode a file as base64 for sending to snekbox."""
    with open(filepath, "rb") as f:
        content = f.read()
    return base64.b64encode(content).decode('utf-8')

# The survival analysis code that will run inside snekbox
SURVIVAL_ANALYSIS_CODE = r"""
import base64
import io
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from lifelines import KaplanMeierFitter, CoxPHFitter
from lifelines.statistics import logrank_test
import warnings
warnings.filterwarnings('ignore')

def decode_and_load_csv(file_data, filename="data.csv"):
    # Decode base64 file data and load as DataFrame
    try:
        decoded_data = base64.b64decode(file_data)
        
        # Write to file first (snekbox can access it)
        with open(filename, "wb") as f:
            f.write(decoded_data)
        
        # Load the CSV
        df = pd.read_csv(filename)
        print(f"✅ Successfully loaded CSV: {df.shape[0]} rows, {df.shape[1]} columns")
        print(f"Columns: {list(df.columns)}")
        return df
    except Exception as e:
        print(f"❌ Error loading CSV: {e}")
        return None

def detect_survival_columns(df):
    # Automatically detect survival analysis columns
    survival_cols = {}
    
    # Look for duration/time columns
    duration_keywords = ['duration', 'time', 'survival', 'followup', 'days', 'months', 'years']
    for col in df.columns:
        if any(keyword in col.lower() for keyword in duration_keywords):
            if df[col].dtype in ['float64', 'int64'] and df[col].min() >= 0:
                survival_cols['duration'] = col
                break
    
    # Look for event columns
    event_keywords = ['event', 'death', 'censored', 'status', 'outcome']
    for col in df.columns:
        if any(keyword in col.lower() for keyword in event_keywords):
            if df[col].dtype in ['int64', 'bool'] and set(df[col].unique()).issubset({0, 1, True, False}):
                survival_cols['event'] = col
                break
    
    # Look for grouping variables (treatment, etc.)
    group_keywords = ['treatment', 'group', 'arm', 'therapy', 'drug']
    for col in df.columns:
        if any(keyword in col.lower() for keyword in group_keywords):
            if df[col].nunique() <= 10:  # Reasonable number of groups
                survival_cols['group'] = col
                break
    
    print(f"🔍 Detected survival columns: {survival_cols}")
    return survival_cols

def perform_kaplan_meier_analysis(df, duration_col, event_col, group_col=None):
    # Perform Kaplan-Meier survival analysis
    print("\\n" + "="*50)
    print("KAPLAN-MEIER SURVIVAL ANALYSIS")
    print("="*50)
    
    results = {}
    
    try:
        # Overall survival curve
        kmf = KaplanMeierFitter()
        kmf.fit(df[duration_col], df[event_col], label='Overall Survival')
        
        # Print summary statistics
        print(f"\\nOverall Survival Summary:")
        print(f"Number of subjects: {len(df)}")
        print(f"Number of events: {df[event_col].sum()}")
        print(f"Median survival time: {kmf.median_survival_time_:.2f}")
        
        results['overall_kmf'] = kmf
        
        # Group-based analysis if group column is available
        if group_col and group_col in df.columns:
            print(f"\\nSurvival by {group_col}:")
            groups = df[group_col].unique()
            results['group_kmfs'] = {}
            
            for group in groups:
                group_data = df[df[group_col] == group]
                group_kmf = KaplanMeierFitter()
                group_kmf.fit(group_data[duration_col], group_data[event_col], 
                            label=f'{group_col}={group}')
                results['group_kmfs'][group] = group_kmf
                
                print(f"  {group}: n={len(group_data)}, events={group_data[event_col].sum()}, "
                      f"median={group_kmf.median_survival_time_:.2f}")
            
            # Perform log-rank test
            if len(groups) == 2:
                group1, group2 = groups
                group1_data = df[df[group_col] == group1]
                group2_data = df[df[group_col] == group2]
                
                test_result = logrank_test(
                    group1_data[duration_col], group2_data[duration_col],
                    group1_data[event_col], group2_data[event_col]
                )
                
                print(f"\\nLog-rank test p-value: {test_result.p_value:.4f}")
                results['logrank_pvalue'] = test_result.p_value
        
        return results
        
    except Exception as e:
        print(f"❌ Error in Kaplan-Meier analysis: {e}")
        return None

def perform_cox_regression(df, duration_col, event_col, covariates=None):
    # Perform Cox proportional hazards regression
    print("\\n" + "="*50)
    print("COX PROPORTIONAL HAZARDS REGRESSION")
    print("="*50)
    
    try:
        # Prepare data for Cox regression
        cox_df = df.copy()
        
        # Auto-detect covariates if not provided
        if covariates is None:
            covariates = []
            for col in cox_df.columns:
                if col not in [duration_col, event_col]:
                    if cox_df[col].dtype in ['float64', 'int64']:
                        covariates.append(col)
                    elif cox_df[col].dtype == 'object' and cox_df[col].nunique() <= 10:
                        # Convert categorical to dummy variables
                        dummies = pd.get_dummies(cox_df[col], prefix=col, drop_first=True)
                        cox_df = pd.concat([cox_df, dummies], axis=1)
                        covariates.extend(dummies.columns.tolist())
        
        print(f"Covariates included: {covariates}")
        
        # Ensure we have the required columns
        required_cols = [duration_col, event_col] + covariates
        cox_data = cox_df[required_cols].dropna()
        
        # Fit Cox model
        cph = CoxPHFitter()
        cph.fit(cox_data, duration_col=duration_col, event_col=event_col)
        
        print("\\nCox Regression Results:")
        print(cph.summary)
        
        # Print hazard ratios
        print("\\nHazard Ratios (95% CI):")
        summary_df = cph.summary
        for covar in covariates:
            if covar in summary_df.index:
                hr = np.exp(summary_df.loc[covar, 'coef'])
                ci_lower = np.exp(summary_df.loc[covar, 'coef lower 95%'])
                ci_upper = np.exp(summary_df.loc[covar, 'coef upper 95%'])
                p_val = summary_df.loc[covar, 'p']
                print(f"  {covar}: HR={hr:.3f} (95% CI: {ci_lower:.3f}-{ci_upper:.3f}), p={p_val:.4f}")
        
        return cph
        
    except Exception as e:
        print(f"❌ Error in Cox regression: {e}")
        return None

def create_survival_plots(km_results, cox_model, df, duration_col, event_col, group_col=None):
    # Create comprehensive survival analysis plots
    print("\\n" + "="*50)
    print("GENERATING SURVIVAL PLOTS")
    print("="*50)
    
    try:
        # Set up the plotting style
        plt.style.use('default')
        sns.set_palette("husl")
        
        # Figure 1: Kaplan-Meier curves
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(16, 12))
        
        # Overall survival curve
        if 'overall_kmf' in km_results:
            km_results['overall_kmf'].plot_survival_function(ax=ax1, ci_show=True)
            ax1.set_title('Overall Survival Curve', fontsize=14, fontweight='bold')
            ax1.set_xlabel('Time')
            ax1.set_ylabel('Survival Probability')
            ax1.grid(True, alpha=0.3)
        
        # Group-specific survival curves
        if 'group_kmfs' in km_results and group_col:
            for group, kmf in km_results['group_kmfs'].items():
                kmf.plot_survival_function(ax=ax2, ci_show=False, label=f'{group_col}={group}')
            ax2.set_title(f'Survival by {group_col}', fontsize=14, fontweight='bold')
            ax2.set_xlabel('Time')
            ax2.set_ylabel('Survival Probability')
            ax2.legend()
            ax2.grid(True, alpha=0.3)
        
        # Event histogram
        ax3.hist(df[df[event_col]==1][duration_col], bins=15, alpha=0.7, 
                color='red', label='Events', density=True)
        ax3.hist(df[df[event_col]==0][duration_col], bins=15, alpha=0.7, 
                color='blue', label='Censored', density=True)
        ax3.set_title('Distribution of Event Times', fontsize=14, fontweight='bold')
        ax3.set_xlabel('Time')
        ax3.set_ylabel('Density')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        
        # Cox model hazard ratios plot
        if cox_model is not None:
            summary_df = cox_model.summary
            hazard_ratios = np.exp(summary_df['coef'])
            ci_lower = np.exp(summary_df['coef lower 95%'])
            ci_upper = np.exp(summary_df['coef upper 95%'])
            
            y_pos = np.arange(len(hazard_ratios))
            ax4.errorbar(hazard_ratios, y_pos, 
                        xerr=[hazard_ratios - ci_lower, ci_upper - hazard_ratios],
                        fmt='o', capsize=5, capthick=2)
            ax4.axvline(x=1, color='red', linestyle='--', alpha=0.7)
            ax4.set_yticks(y_pos)
            ax4.set_yticklabels(hazard_ratios.index)
            ax4.set_xlabel('Hazard Ratio')
            ax4.set_title('Cox Regression Hazard Ratios', fontsize=14, fontweight='bold')
            ax4.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig('survival_analysis_plots.png', dpi=300, bbox_inches='tight')
        plt.close()
        print("✅ Created survival_analysis_plots.png")
        
        # Figure 2: Additional diagnostic plots
        if cox_model is not None:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
            
            # Residuals plot
            try:
                residuals = cox_model.compute_residuals(df, 'martingale')
                ax1.scatter(df[duration_col], residuals, alpha=0.6)
                ax1.axhline(y=0, color='red', linestyle='--')
                ax1.set_xlabel('Time')
                ax1.set_ylabel('Martingale Residuals')
                ax1.set_title('Cox Model Residuals')
                ax1.grid(True, alpha=0.3)
            except:
                ax1.text(0.5, 0.5, 'Residuals plot\\nnot available', 
                        ha='center', va='center', transform=ax1.transAxes)
                ax1.set_title('Cox Model Residuals')
            
            # Survival function comparison
            if 'overall_kmf' in km_results:
                km_results['overall_kmf'].plot_survival_function(ax=ax2, label='Kaplan-Meier')
                # Note: We skip Cox survival function plotting to avoid complexity
                ax2.set_title('Model Comparison')
                ax2.grid(True, alpha=0.3)
            
            plt.tight_layout()
            plt.savefig('survival_diagnostics.png', dpi=300, bbox_inches='tight')
            plt.close()
            print("✅ Created survival_diagnostics.png")
        
    except Exception as e:
        print(f"❌ Error creating plots: {e}")

def generate_survival_report(df, km_results, cox_model, duration_col, event_col, group_col=None):
    # Generate a comprehensive text report
    print("\\n" + "="*50)
    print("GENERATING SURVIVAL ANALYSIS REPORT")
    print("="*50)
    
    try:
        report_lines = []
        report_lines.append("SURVIVAL ANALYSIS REPORT")
        report_lines.append("=" * 60)
        report_lines.append(f"Analysis Date: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"Dataset: {df.shape[0]} subjects, {df.shape[1]} variables")
        report_lines.append("")
        
        # Data summary
        report_lines.append("DATA SUMMARY:")
        report_lines.append(f"Duration column: {duration_col}")
        report_lines.append(f"Event column: {event_col}")
        report_lines.append(f"Group column: {group_col if group_col else 'None'}")
        report_lines.append(f"Number of events: {df[event_col].sum()}")
        report_lines.append(f"Number censored: {(1-df[event_col]).sum()}")
        report_lines.append(f"Median follow-up: {df[duration_col].median():.2f}")
        report_lines.append("")
        
        # Kaplan-Meier results
        if 'overall_kmf' in km_results:
            kmf = km_results['overall_kmf']
            report_lines.append("KAPLAN-MEIER ANALYSIS:")
            report_lines.append(f"Median survival time: {kmf.median_survival_time_:.2f}")
            
            # Survival probabilities at key time points
            time_points = [df[duration_col].quantile(0.25), 
                          df[duration_col].median(), 
                          df[duration_col].quantile(0.75)]
            for tp in time_points:
                if not pd.isna(tp):
                    surv_prob = kmf.survival_function_at_times(tp).values[0]
                    report_lines.append(f"Survival probability at t={tp:.1f}: {surv_prob:.3f}")
            report_lines.append("")
        
        # Group comparison
        if 'group_kmfs' in km_results and group_col:
            report_lines.append(f"SURVIVAL BY {group_col.upper()}:")
            for group, kmf in km_results['group_kmfs'].items():
                group_data = df[df[group_col] == group]
                report_lines.append(f"{group}: n={len(group_data)}, "
                                  f"events={group_data[event_col].sum()}, "
                                  f"median={kmf.median_survival_time_:.2f}")
            
            if 'logrank_pvalue' in km_results:
                report_lines.append(f"Log-rank test p-value: {km_results['logrank_pvalue']:.4f}")
            report_lines.append("")
        
        # Cox regression results
        if cox_model is not None:
            report_lines.append("COX REGRESSION ANALYSIS:")
            report_lines.append(f"Concordance index: {cox_model.concordance_index_:.3f}")
            summary_df = cox_model.summary
            
            for covar in summary_df.index:
                hr = np.exp(summary_df.loc[covar, 'coef'])
                ci_lower = np.exp(summary_df.loc[covar, 'coef lower 95%'])
                ci_upper = np.exp(summary_df.loc[covar, 'coef upper 95%'])
                p_val = summary_df.loc[covar, 'p']
                report_lines.append(f"{covar}: HR={hr:.3f} "
                                  f"(95% CI: {ci_lower:.3f}-{ci_upper:.3f}), p={p_val:.4f}")
        
        # Write report to file
        with open('survival_analysis_report.txt', 'w') as f:
            f.write('\\n'.join(report_lines))
        
        print("✅ Created survival_analysis_report.txt")
        
        # Also print to console
        for line in report_lines:
            print(line)
            
    except Exception as e:
        print(f"❌ Error generating report: {e}")

def main():
    # Main survival analysis function
    print("COMPREHENSIVE SURVIVAL ANALYSIS")
    print("=" * 60)
    
    # The CSV data should be passed as a base64 encoded string
    # In a real scenario, this would come from the API request
    csv_base64 = globals().get('CSV_FILE_DATA', None)
    
    if csv_base64 is None:
        print("❌ No CSV data provided. Please include CSV_FILE_DATA in the request.")
        return
    
    # Step 1: Load and examine the data
    df = decode_and_load_csv(csv_base64)
    if df is None:
        return
    
    print("\\nDataset preview:")
    print(df.head())
    print("\\nDataset info:")
    print(df.info())
    
    # Step 2: Detect survival analysis columns
    survival_cols = detect_survival_columns(df)
    
    if 'duration' not in survival_cols or 'event' not in survival_cols:
        print("❌ Could not detect required survival columns (duration and event)")
        print("Please ensure your CSV has columns indicating survival time and event status")
        return
    
    duration_col = survival_cols['duration']
    event_col = survival_cols['event']
    group_col = survival_cols.get('group', None)
    
    # Step 3: Perform Kaplan-Meier analysis
    km_results = perform_kaplan_meier_analysis(df, duration_col, event_col, group_col)
    if km_results is None:
        return
    
    # Step 4: Perform Cox regression
    cox_model = perform_cox_regression(df, duration_col, event_col)
    
    # Step 5: Create plots
    create_survival_plots(km_results, cox_model, df, duration_col, event_col, group_col)
    
    # Step 6: Generate comprehensive report
    generate_survival_report(df, km_results, cox_model, duration_col, event_col, group_col)
    
    print("\\n" + "=" * 60)
    print("SURVIVAL ANALYSIS COMPLETE!")
    print("Generated files:")
    print("- survival_analysis_plots.png")
    print("- survival_diagnostics.png") 
    print("- survival_analysis_report.txt")
    print("=" * 60)

if __name__ == "__main__":
    main()
"""

def run_survival_analysis_on_snekbox(csv_filepath):
    """Send CSV file to snekbox and run survival analysis."""
    
    # Encode CSV file
    print(f"📁 Encoding {csv_filepath}...")
    csv_base64 = encode_file_for_snekbox(csv_filepath)
    print(f"✅ CSV encoded: {len(csv_base64)} characters")
    
    # Prepare the code with the CSV data embedded
    code_with_data = f"""
CSV_FILE_DATA = '''{csv_base64}'''

{SURVIVAL_ANALYSIS_CODE}
"""
    
    # Send to snekbox
    print("🚀 Sending to snekbox for analysis...")
    payload = {
        "input": code_with_data,
        "executable_path": "/snekbin/python/default/bin/python"
    }
    
    try:
        resp = requests.post(
            "http://localhost:8060/eval",
            headers={"Content-Type": "application/json"},
            data=json.dumps(payload),
            timeout=180,  # Longer timeout for complex analysis
        )
        
        resp.raise_for_status()
        data = resp.json()
        
        print(f"📊 Analysis complete! Return code: {data['returncode']}")
        
        if data['returncode'] != 0:
            print("❌ Error occurred during analysis:")
            print("STDOUT:", data.get('stdout', ''))
            if 'stderr' in data:
                print("STDERR:", data['stderr'])
            return
        
        # Print the analysis output
        print("\n" + "="*60)
        print("ANALYSIS OUTPUT:")
        print("="*60)
        print(data['stdout'])
        
        # Save returned files
        print("\n" + "="*60)
        print("SAVING GENERATED FILES:")
        print("="*60)
        
        os.makedirs("survival_output", exist_ok=True)
        
        for f in data.get("files", []):
            path = f["path"]
            content_b64 = f["content"]
            filename = os.path.basename(path)
            out_path = os.path.join("survival_output", filename)
            
            with open(out_path, "wb") as fp:
                fp.write(base64.b64decode(content_b64))
            print(f"💾 Saved: {out_path}")
        
        print(f"\n✅ Survival analysis complete! Check the 'survival_output' folder for results.")
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Request error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")

def main():
    """Main function to demonstrate the complete workflow."""
    print("SNEKBOX SURVIVAL ANALYSIS DEMO")
    print("=" * 50)
    
    # Step 1: Create sample CSV data (or use your own)
    print("Step 1: Creating sample survival data...")
    create_sample_csv()
    
    # You can replace this with your own CSV file
    csv_file = "survival_data.csv"
    
    if not os.path.exists(csv_file):
        print(f"❌ CSV file {csv_file} not found!")
        return
    
    # Step 2: Run survival analysis on snekbox
    print(f"\nStep 2: Running survival analysis on {csv_file}...")
    run_survival_analysis_on_snekbox(csv_file)
    
    print("\n🎉 Demo complete!")
    print("\nTo use with your own data:")
    print("1. Replace 'survival_data.csv' with your CSV file path")
    print("2. Ensure your CSV has columns for:")
    print("   - Survival time (duration/time/followup)")
    print("   - Event indicator (event/death/status: 0=censored, 1=event)")
    print("   - Optional: grouping variable (treatment/group)")
    print("3. Run this script")

if __name__ == "__main__":
    main()