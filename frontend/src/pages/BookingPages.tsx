import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight, CalendarDays, CarFront, Check, Clock3, RefreshCw,
  ShieldCheck, Users, XCircle,
} from "lucide-react";
import {
  approveBooking, approveNearbyBookingPoints, cancelBooking, declineBooking, getDriverBookingRequests, rateBooking, openBookingDispute,
  getMyBookings, type BookingRecord, type BookingStatus,
} from "../services/bookings";
import { confirmBookingTestCompletion, getDriverTestPayouts, createBookingRazorpayOrder, verifyBookingRazorpayPayment, markBookingRazorpayPaymentFailed, launchRazorpayCheckout } from "../services/finance";

const statusTitle:Record<BookingStatus,string> = {
  pending:"Awaiting driver response",
  confirmed:"Confirmed",
  declined:"Declined",
  cancelled:"Cancelled",
};
const money=(value:string|number)=>new Intl.NumberFormat("en-IN",{
  style:"currency",currency:"INR",maximumFractionDigits:0,
}).format(Number(value||0));
const dateLabel=(value:string)=>new Date(value+"T00:00:00").toLocaleDateString(
  "en-IN",{weekday:"short",day:"numeric",month:"short",year:"numeric"},
);
function BookingStatusPill({status}:{status:BookingStatus}) {
  return <span className={"wt-booking-status wt-booking-"+status}>{statusTitle[status]}</span>;
}
function BookingEmpty({driver}:{driver?:boolean}) {
  return <div className="wt-market-empty"><CalendarDays/><b>{driver?"No booking requests yet.":"You haven't requested a journey yet."}</b><p>{driver?"Passenger requests for your published journeys will appear here.":"Find a journey and request the seats you need. The driver must confirm before seats are reserved."}</p><Link to={driver?"/publish":"/search"} className="wt-btn wt-btn-primary">{driver?"Share a journey":"Find a journey"} <ArrowRight size={14}/></Link></div>;
}
function BookingNotice({text,kind="success"}:{text:string;kind?:"success"|"error"}) {
  return <div className={"wt-market-notice "+kind} role={kind==="error"?"alert":"status"}>{text}</div>;
}

export function PassengerBookingsContent() {
  const [bookings,setBookings]=useState<BookingRecord[]>([]);
  const [loading,setLoading]=useState(true);
  const [busyId,setBusyId]=useState<number|null>(null);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [ratingStars,setRatingStars]=useState("5");
  const [disputeDescriptions,setDisputeDescriptions]=useState<Record<number,string>>({});
  const load=()=>{
    setLoading(true);setError("");
    getMyBookings().then(setBookings)
      .catch(err=>setError(err instanceof Error?err.message:"Could not load your bookings."))
      .finally(()=>setLoading(false));
  };
  useEffect(()=>{load();},[]);
  const submitDispute=async(booking:BookingRecord)=>{
    const description=disputeDescriptions[booking.id]??"";
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const result=await openBookingDispute(booking.id,"booking_issue",description);
      setNotice(result.detail);
      setDisputeDescriptions(values=>({...values,[booking.id]:""}));
    }catch(err){setError(err instanceof Error?err.message:"Dispute could not be submitted.");}
    finally{setBusyId(null);}
  };
  const submitRating=async(booking:BookingRecord)=>{
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const result=await rateBooking(booking.id,Number(ratingStars));
      setNotice(result.detail);
    }catch(err){setError(err instanceof Error?err.message:"Rating could not be submitted.");}
    finally{setBusyId(null);}
  };
  const payBooking=async(booking:BookingRecord)=>{
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const checkout=await createBookingRazorpayOrder(booking.id);
      await launchRazorpayCheckout({
        keyId:checkout.key_id,orderId:checkout.order.id,amount:checkout.order.amount,
        currency:checkout.order.currency,customerName:checkout.customer.name,
        customerEmail:checkout.customer.email,
        onSuccess:async response=>{
          try{
            const verified=await verifyBookingRazorpayPayment(booking.id,response);
            setNotice(verified.detail+" WayTogether absorbs the Razorpay processing fee; your checkout amount and the driver's agreed amount are unchanged.");load();
          }catch(err){setError(err instanceof Error?err.message:"Payment verification failed. Contact support before retrying.");}
          finally{setBusyId(null);}
        },
        onFailure:async reason=>{
          try{await markBookingRazorpayPaymentFailed(booking.id,reason);}catch{/* keep original checkout error */}
          setError(reason);setBusyId(null);load();
        },
        onDismiss:()=>{setNotice("Checkout closed. No payment was confirmed; you can retry.");setBusyId(null);load();},
      });
    }catch(err){setError(err instanceof Error?err.message:"Razorpay checkout could not be started.");setBusyId(null);}
  };
  const confirmRide=async(booking:BookingRecord)=>{
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const result=await confirmBookingTestCompletion(booking.id);
      setNotice(result.payout?result.payout.note+" Driver ledger: ₹"+result.payout.amount+"; WayTogether commission: ₹"+result.payout.platform_fee:result.detail);
      load();
    }catch(err){setError(err instanceof Error?err.message:"Completion confirmation failed.");}
    finally{setBusyId(null);}
  };
  const cancel=async(booking:BookingRecord)=>{
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const result=await cancelBooking(booking.id);
      setNotice(result.detail);
      load();
    }catch(err){setError(err instanceof Error?err.message:"Booking could not be cancelled.");}
    finally{setBusyId(null);}
  };
  return <div className="wt-market-dashboard-page">
    <div className="wt-dash-heading"><div><span className="wt-eyebrow">PASSENGER WORKSPACE</span><h1>My bookings.</h1><p>Track requests, driver confirmations and your upcoming shared journeys.</p></div><Link to="/search" className="wt-btn wt-btn-primary">Find a journey <ArrowRight size={14}/></Link></div>
    <div className="wt-verification-intro"><ShieldCheck/><div><b>Booking confirmation</b><small>A request is not a reservation. Your seats become reserved only after the driver confirms your request.</small></div></div>
    {error&&<BookingNotice text={error} kind="error"/>}{notice&&<BookingNotice text={notice}/>}
    {loading?<div className="wt-market-empty"><RefreshCw className="wt-spin"/>Loading your bookings…</div>:bookings.length===0?<BookingEmpty/>:
      <div className="wt-booking-list">{bookings.map(booking=><article className="wt-panel wt-booking-card" key={booking.id}>
        <div className="wt-booking-card-head"><span>Booking #{booking.id}</span><BookingStatusPill status={booking.status}/></div>
        <h2>{booking.journey_origin} <ArrowRight size={15}/> {booking.journey_destination}</h2>
        <div className="wt-booking-meta"><span><CalendarDays size={13}/>{dateLabel(booking.travel_date)}</span><span><Clock3 size={13}/>{booking.departure_time.slice(0,5)}</span><span><Users size={13}/>{booking.seats_requested} seat(s)</span></div>
        <div className="wt-booking-details"><span>Driver <b>{booking.driver_name}</b></span><span>Vehicle <b>{booking.vehicle_name||"Details unlock after payment"}</b></span></div>
        {booking.contact_details_released&&<div className="wt-contact-profile">
          <div className="wt-contact-profile-head">
            {booking.driver_photo_url?<img src={booking.driver_photo_url} alt={booking.driver_name+" profile"}/>:<span className="wt-contact-avatar">{booking.driver_name?.charAt(0)||"D"}</span>}
            <div><b>{booking.driver_name}</b><small>Verified driver · contact shared after payment</small></div>
          </div>
          {booking.driver_phone&&<a className="wt-contact-phone" href={"tel:"+booking.driver_phone}>Phone: {booking.driver_phone}</a>}
          <div className="wt-contact-vehicle"><b><CarFront size={15}/> Vehicle details</b>
            <span>Vehicle name: {booking.vehicle_name||"—"}</span>
            <span>Type: {booking.vehicle_type||"—"}{booking.vehicle_category?" · "+booking.vehicle_category:""}</span>
            <span>Registration number: {booking.vehicle_registration_number||"—"}</span>
          </div>
        </div>}
        {booking.status==="confirmed"&&!booking.contact_details_released&&<p className="wt-booking-footnote">Complete the Razorpay payment to unlock the other participant’s contact details and private messages.</p>}
        {booking.request_message&&<p className="wt-booking-message">Your note: {booking.request_message}</p>}
        {booking.driver_response&&<p className="wt-booking-message driver">Driver response: {booking.driver_response}</p>}
        {(booking.status==="pending"||booking.status==="confirmed")&&<div className="wt-booking-contribution"><span>Passenger total · {booking.seats_requested} seat(s)</span><b>{money(booking.estimated_contribution_total)}</b><small>Driver amount: {money(booking.driver_amount_total)} · Platform commission (30%): {money(booking.platform_fee_total)} · {money(booking.passenger_total_per_passenger)} per seat · Razorpay fees paid by WayTogether</small></div>}
        {booking.status==="confirmed"&&<div className="wt-booking-actions">
          {booking.booking_payment_status!=="captured"?<button type="button" className="wt-btn wt-btn-primary" disabled={busyId===booking.id} onClick={()=>payBooking(booking)}>{busyId===booking.id?"Opening secure checkout…":"Pay "+money(booking.estimated_contribution_total)+" with Razorpay"}</button>:<span className="wt-payment-confirmed">Payment verified · contacts and messages unlocked</span>}
          {booking.booking_payment_status==="captured"&&<button type="button" className="wt-btn wt-btn-outline" disabled={busyId===booking.id||booking.passenger_completed} onClick={()=>confirmRide(booking)}>{booking.passenger_completed?"Completion confirmed":"Confirm ride completed"}</button>}
        </div>}
        {booking.status==="confirmed"&&<details className="wt-booking-message"><summary>Report a booking issue</summary><textarea rows={3} maxLength={4000} value={disputeDescriptions[booking.id]??""} onChange={e=>setDisputeDescriptions(values=>({...values,[booking.id]:e.target.value}))} placeholder="Describe the issue (at least 20 characters)."/><button type="button" className="wt-btn wt-btn-outline" disabled={busyId===booking.id||(disputeDescriptions[booking.id]??"").trim().length<20} onClick={()=>submitDispute(booking)}>Submit report</button></details>}
        {booking.passenger_completed&&booking.driver_completed&&<div className="wt-booking-actions"><label className="wt-field"><span>Rate your journey partner</span><select value={ratingStars} onChange={e=>setRatingStars(e.target.value)}>{[5,4,3,2,1].map(n=><option key={n} value={n}>{n} star{n===1?"":"s"}</option>)}</select></label><button type="button" className="wt-btn wt-btn-outline" disabled={busyId===booking.id} onClick={()=>submitRating(booking)}>Submit rating</button></div>}
        {booking.status==="pending"&&<p className="wt-booking-footnote">Waiting for the driver to approve or decline. These seats are not reserved yet. The shown price is the published estimate.</p>}
        <div className="wt-booking-actions"><Link to={"/journeys/"+booking.journey_id} className="wt-text-link">View journey details</Link>{(booking.status==="pending"||booking.status==="confirmed")&&<button type="button" className="wt-btn wt-btn-outline" disabled={busyId===booking.id} onClick={()=>cancel(booking)}><XCircle size={14}/> Cancel booking</button>}{booking.contact_details_released&&<span className="wt-booking-footnote">Paid booking cancellations follow the published refund tiers. Live-provider refunds may require support processing.</span>}</div>
      </article>)}</div>}
    <p className="wt-market-footnote">Cancellation refunds: more than 24 hours before departure — 100%; 6–24 hours — 90%; under 6 hours — 50%; driver cancellation — 100%. Any retained amount remains unallocated until the driver/platform split policy is approved. Live-provider refunds may require support processing. Razorpay is currently restricted to Test Mode; test payments do not charge real money.</p>
  </div>;
}

export function DriverBookingRequestsContent() {
  const [bookings,setBookings]=useState<BookingRecord[]>([]);
  const [filter,setFilter]=useState("all");
  const [responses,setResponses]=useState<Record<number,string>>({});
  const [loading,setLoading]=useState(true);
  const [busyId,setBusyId]=useState<number|null>(null);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [ratingStars,setRatingStars]=useState("5");
  const [disputeDescriptions,setDisputeDescriptions]=useState<Record<number,string>>({});
  const [payouts,setPayouts]=useState<Array<{booking_id:number;driver_amount:string;platform_fee:string;status:string;note:string}>>([]);
  const load=()=>{
    setLoading(true);setError("");
    Promise.all([getDriverBookingRequests(filter),getDriverTestPayouts()]).then(([items,ledger])=>{setBookings(items);setPayouts(ledger);})
      .catch(err=>setError(err instanceof Error?err.message:"Could not load booking requests or payout ledger."))
      .finally(()=>setLoading(false));
  };
  useEffect(()=>{load();},[filter]);
  const submitDispute=async(booking:BookingRecord)=>{
    const description=disputeDescriptions[booking.id]??"";
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const result=await openBookingDispute(booking.id,"booking_issue",description);
      setNotice(result.detail);
      setDisputeDescriptions(values=>({...values,[booking.id]:""}));
    }catch(err){setError(err instanceof Error?err.message:"Dispute could not be submitted.");}
    finally{setBusyId(null);}
  };
  const submitRating=async(booking:BookingRecord)=>{
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const result=await rateBooking(booking.id,Number(ratingStars));
      setNotice(result.detail);
    }catch(err){setError(err instanceof Error?err.message:"Rating could not be submitted.");}
    finally{setBusyId(null);}
  };
  const confirmRide=async(booking:BookingRecord)=>{
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const result=await confirmBookingTestCompletion(booking.id);
      setNotice(result.payout?result.payout.note+" Driver ledger: ₹"+result.payout.amount+"; WayTogether commission: ₹"+result.payout.platform_fee:result.detail);
      load();
    }catch(err){setError(err instanceof Error?err.message:"Completion confirmation failed.");}
    finally{setBusyId(null);}
  };
  const approveNearby=async(booking:BookingRecord)=>{
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const result=await approveNearbyBookingPoints(booking.id);
      setNotice(result.detail);
      load();
    }catch(err){setError(err instanceof Error?err.message:"Nearby pickup/drop-off approval failed.");}
    finally{setBusyId(null);}
  };
  const decide=async(booking:BookingRecord,decision:"approve"|"decline")=>{
    setBusyId(booking.id);setError("");setNotice("");
    try{
      const response=responses[booking.id]??"";
      const result=decision==="approve"
        ?await approveBooking(booking.id,response)
        :await declineBooking(booking.id,response);
      setNotice(result.detail);
      load();
    }catch(err){setError(err instanceof Error?err.message:"Booking decision failed.");}
    finally{setBusyId(null);}
  };
  return <div className="wt-market-dashboard-page">
    <div className="wt-dash-heading"><div><span className="wt-eyebrow">DRIVER WORKSPACE</span><h1>Booking requests.</h1><p>Review passenger requests and approve only the seats you can offer.</p></div><Link to="/dashboard/driver/journeys" className="wt-btn wt-btn-outline"><CarFront size={14}/> My journeys</Link></div>
    <div className="wt-verification-intro"><ShieldCheck/><div><b>Seat availability is protected</b><small>Approving a request reserves its seats in a database transaction. Pending requests do not hold seats, and the system will prevent approvals that exceed capacity.</small></div></div>
    {error&&<BookingNotice text={error} kind="error"/>}{notice&&<BookingNotice text={notice}/>}
    <div className="wt-booking-filter-row">
      <label><span>Filter requests</span><select value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All requests</option><option value="pending">Pending</option><option value="confirmed">Confirmed</option><option value="declined">Declined</option><option value="cancelled">Cancelled</option></select></label>
      <button type="button" className="wt-btn wt-btn-outline" onClick={load}><RefreshCw size={14}/> Refresh</button>
    </div>
    {loading?<div className="wt-market-empty"><RefreshCw className="wt-spin"/>Loading booking requests…</div>:bookings.length===0?<BookingEmpty driver/>:
      <div className="wt-booking-list">{bookings.map(booking=><article className="wt-panel wt-booking-card" key={booking.id}>
        <div className="wt-booking-card-head"><span>Booking #{booking.id}</span><BookingStatusPill status={booking.status}/></div>
        <h2>{booking.journey_origin} <ArrowRight size={15}/> {booking.journey_destination}</h2>
        <div className="wt-booking-meta"><span><CalendarDays size={13}/>{dateLabel(booking.travel_date)}</span><span><Clock3 size={13}/>{booking.departure_time.slice(0,5)}</span><span><Users size={13}/>{booking.seats_requested} seat(s) requested</span></div>
        <div className="wt-booking-details"><span>Passenger <b>{booking.passenger_name}</b></span><span>Vehicle <b>{booking.vehicle_name||"Details unlock after payment"}</b></span></div>
        {booking.contact_details_released&&<div className="wt-contact-profile wt-passenger-contact-profile">
          <div className="wt-contact-profile-head">
            {booking.passenger_photo_url?<img src={booking.passenger_photo_url} alt={booking.passenger_name+" profile"}/>:<span className="wt-contact-avatar">{booking.passenger_name?.charAt(0)||"P"}</span>}
            <div><b>{booking.passenger_name||"Passenger"}</b><small>Passenger details · payment verified</small></div>
          </div>
          {booking.passenger_phone?<a className="wt-contact-phone" href={"tel:"+booking.passenger_phone}>Phone: {booking.passenger_phone}</a>:<p className="wt-contact-missing">Passenger phone number has not been added to their account.</p>}
          <div className="wt-contact-vehicle"><b><CarFront size={15}/> Journey vehicle</b>
            <span>Vehicle name: {booking.vehicle_name||"—"}</span>
            <span>Type: {booking.vehicle_type||"—"}{booking.vehicle_category?" · "+booking.vehicle_category:""}</span>
            <span>Registration number: {booking.vehicle_registration_number||"—"}</span>
          </div>
        </div>}
        {booking.status==="confirmed"&&!booking.contact_details_released&&<p className="wt-booking-footnote">Passenger name, profile photo and phone number are shown here after the passenger payment is successfully verified.</p>}
        {booking.request_message&&<p className="wt-booking-message">Passenger note: {booking.request_message}</p>}
        {booking.route_segment&&<div className="wt-booking-message"><b>Passenger route:</b> {booking.route_segment.pickup_name} → {booking.route_segment.dropoff_name} · {booking.route_segment.distance_km} km · {money(booking.route_segment.passenger_total_per_passenger)} per seat</div>}
        {booking.status==="pending"&&booking.route_segment&&!booking.route_segment.nearby_points_approved&&<div className="wt-booking-actions"><span className="wt-booking-footnote">Nearby pickup/drop-off points require your approval.</span><button type="button" className="wt-btn wt-btn-outline" disabled={busyId===booking.id} onClick={()=>approveNearby(booking)}>Approve nearby points</button></div>}
        {(booking.status==="pending"||booking.status==="confirmed")&&<div className="wt-booking-contribution"><span>Passenger total · {booking.seats_requested} seat(s)</span><b>{money(booking.estimated_contribution_total)}</b><small>Driver amount: {money(booking.driver_amount_total)} · Platform fee (30%): {money(booking.platform_fee_total)} · {money(booking.passenger_total_per_passenger)} per seat</small></div>}
        {booking.status==="pending"&&<>
          <label className="wt-field wt-booking-response"><span>Optional response to passenger</span><input value={responses[booking.id]??""} onChange={e=>setResponses(v=>({...v,[booking.id]:e.target.value}))} maxLength={500} placeholder="Add a pickup instruction or response"/></label>
          <div className="wt-booking-actions"><button type="button" className="wt-btn wt-btn-outline" disabled={busyId===booking.id} onClick={()=>decide(booking,"decline")}>Decline</button><button type="button" className="wt-btn wt-btn-primary" disabled={busyId===booking.id} onClick={()=>decide(booking,"approve")}><Check size={14}/> Approve and reserve seats</button></div>
        </>}
        {booking.status==="confirmed"&&<details className="wt-booking-message"><summary>Report a booking issue</summary><textarea rows={3} maxLength={4000} value={disputeDescriptions[booking.id]??""} onChange={e=>setDisputeDescriptions(values=>({...values,[booking.id]:e.target.value}))} placeholder="Describe the issue (at least 20 characters)."/><button type="button" className="wt-btn wt-btn-outline" disabled={busyId===booking.id||(disputeDescriptions[booking.id]??"").trim().length<20} onClick={()=>submitDispute(booking)}>Submit report</button></details>}
        {booking.passenger_completed&&booking.driver_completed&&<div className="wt-booking-actions"><label className="wt-field"><span>Rate your passenger</span><select value={ratingStars} onChange={e=>setRatingStars(e.target.value)}>{[5,4,3,2,1].map(n=><option key={n} value={n}>{n} star{n===1?"":"s"}</option>)}</select></label><button type="button" className="wt-btn wt-btn-outline" disabled={busyId===booking.id} onClick={()=>submitRating(booking)}>Submit rating</button></div>}
        {booking.status==="confirmed"&&booking.booking_payment_status==="captured"&&<div className="wt-booking-actions"><span className="wt-booking-footnote">Passenger completion: {booking.passenger_completed?"confirmed":"waiting"} · Driver completion: {booking.driver_completed?"confirmed":"waiting"}</span>{!booking.driver_completed&&booking.booking_payment_status==="captured"&&<button type="button" className="wt-btn wt-btn-primary" disabled={busyId===booking.id} onClick={()=>confirmRide(booking)}>Confirm ride completed</button>}</div>}
        {booking.status!=="pending"&&booking.driver_response&&<p className="wt-booking-message driver">Your response: {booking.driver_response}</p>}
        <div className="wt-booking-bottom-link"><Link to={"/journeys/"+booking.journey_id} className="wt-text-link">View journey</Link></div>
      </article>)}</div>}
    <section className="wt-panel wt-booking-card"><h2>Test payout ledger</h2><p className="wt-booking-footnote">After both parties confirm ride completion, the driver UPI ID is saved with the payout record. This is a simulated ledger only: no UPI transfer or bank settlement is sent. Add or update your UPI ID in Profile before confirming completion.</p>{payouts.length===0?<p className="wt-booking-footnote">No completed test payout records yet.</p>:payouts.map(item=><div className="wt-booking-contribution" key={item.booking_id}><span>Booking #{item.booking_id} · {item.status}</span><b>{money(item.driver_amount)} driver</b><small>WayTogether commission: {money(item.platform_fee)} · {item.note}</small></div>)}</section>
    <p className="wt-market-footnote">All payout ledger entries are test-only and do not move money.</p>
  </div>;
}
