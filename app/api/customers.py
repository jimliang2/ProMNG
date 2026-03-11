from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.core.database import get_db
from app.models import models
from app.api.auth import get_current_user
from pydantic import BaseModel, field_validator

router = APIRouter()

class CustomerCreate(BaseModel):
    name: str
    company_name: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    country: Optional[str] = None
    customer_type: Optional[str] = None
    status: str = "active"
    notes: Optional[str] = None

    @field_validator('name')
    @classmethod
    def name_not_empty(cls, v):
        v = v.strip()
        if len(v) < 1 or len(v) > 200:
            raise ValueError('客戶名稱長度需為 1-200 字元')
        return v

class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    company_name: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    country: Optional[str] = None
    customer_type: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None

class CustomerResponse(BaseModel):
    id: int
    name: str
    company_name: Optional[str]
    contact_person: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    address: Optional[str]
    country: Optional[str]
    customer_type: Optional[str]
    status: str
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

@router.get("/customers", response_model=List[CustomerResponse])
def get_customers(
    search: Optional[str] = None,
    status: Optional[str] = None,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(models.Customer)
    if search:
        query = query.filter(
            (models.Customer.name.contains(search)) |
            (models.Customer.company_name.contains(search)) |
            (models.Customer.contact_person.contains(search))
        )
    if status:
        query = query.filter(models.Customer.status == status)
    return query.order_by(models.Customer.created_at.desc()).all()

@router.get("/customers/{customer_id}", response_model=CustomerResponse)
def get_customer(customer_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    customer = db.query(models.Customer).filter(models.Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer

@router.post("/customers", response_model=CustomerResponse)
def create_customer(customer: CustomerCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    db_customer = models.Customer(**customer.model_dump())
    db.add(db_customer)
    db.commit()
    db.refresh(db_customer)
    return db_customer

@router.put("/customers/{customer_id}", response_model=CustomerResponse)
def update_customer(customer_id: int, customer_update: CustomerUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    customer = db.query(models.Customer).filter(models.Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    for key, value in customer_update.model_dump(exclude_unset=True).items():
        setattr(customer, key, value)
    db.commit()
    db.refresh(customer)
    return customer

@router.delete("/customers/{customer_id}")
def delete_customer(customer_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    customer = db.query(models.Customer).filter(models.Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    # Cascade: delete quotes, clear sample request refs
    db.query(models.Quote).filter(models.Quote.customer_id == customer_id).delete()
    db.query(models.SampleRequest).filter(models.SampleRequest.customer_id == customer_id).update({models.SampleRequest.customer_id: None}, synchronize_session='fetch')
    db.delete(customer)
    db.commit()
    return {"message": "Customer deleted"}

class QuoteCreate(BaseModel):
    quote_no: str
    customer_id: int
    product_id: Optional[int] = None
    quantity: int = 1000
    unit_price: float = 0
    currency: str = "USD"
    valid_until: Optional[datetime] = None
    status: str = "draft"
    notes: Optional[str] = None

class QuoteUpdate(BaseModel):
    customer_id: Optional[int] = None
    product_id: Optional[int] = None
    quantity: Optional[int] = None
    unit_price: Optional[float] = None
    currency: Optional[str] = None
    valid_until: Optional[datetime] = None
    status: Optional[str] = None
    notes: Optional[str] = None

class QuoteResponse(BaseModel):
    id: int
    quote_no: str
    customer_id: int
    product_id: Optional[int]
    quantity: int
    unit_price: float
    total_amount: float
    currency: str
    valid_until: Optional[datetime]
    status: str
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

@router.get("/quotes", response_model=List[QuoteResponse])
def get_quotes(
    customer_id: Optional[int] = None,
    status: Optional[str] = None,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(models.Quote)
    if customer_id:
        query = query.filter(models.Quote.customer_id == customer_id)
    if status:
        query = query.filter(models.Quote.status == status)
    return query.order_by(models.Quote.created_at.desc()).all()

@router.post("/quotes", response_model=QuoteResponse)
def create_quote(quote: QuoteCreate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    quote_data = quote.model_dump()
    quote_data["total_amount"] = quote_data["quantity"] * quote_data["unit_price"]
    db_quote = models.Quote(**quote_data)
    db.add(db_quote)
    db.commit()
    db.refresh(db_quote)
    return db_quote

@router.put("/quotes/{quote_id}", response_model=QuoteResponse)
def update_quote(quote_id: int, quote_update: QuoteUpdate, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    quote = db.query(models.Quote).filter(models.Quote.id == quote_id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")
    
    update_data = quote_update.model_dump(exclude_unset=True)
    if "quantity" in update_data or "unit_price" in update_data:
        quote.quantity = update_data.get("quantity", quote.quantity)
        quote.unit_price = update_data.get("unit_price", quote.unit_price)
        quote.total_amount = quote.quantity * quote.unit_price
    
    for key, value in update_data.items():
        if key not in ["quantity", "unit_price"]:
            setattr(quote, key, value)
    
    db.commit()
    db.refresh(quote)
    return quote

@router.delete("/quotes/{quote_id}")
def delete_quote(quote_id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    quote = db.query(models.Quote).filter(models.Quote.id == quote_id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")
    db.delete(quote)
    db.commit()
    return {"message": "Quote deleted"}
